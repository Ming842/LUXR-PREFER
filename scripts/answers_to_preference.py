import math

from pathlib import Path
from typing import Counter

import numpy as np
import pandas as pd
from scipy.stats import gmean

def process_patient_data(patient_data) -> dict:
    """
    Process the patient data after loading.
    """
    answers = ['Helemaal mee oneens',
               'Oneens',
               'Neutraal',
               'Eens',
               'Helemaal mee eens'] # Dutch Likert scale answers
    answer_score = [0.01,
                    0.5,
                    1,
                    1.5,
                    2] # Corresponding scores
    answer_to_score = dict(zip(answers, answer_score)) # Mapping answers to scores

    patient_data = patient_data.iloc[-1, 5:] # strip to questions only

    # get main question prefixes
    cols = patient_data.index.tolist()
    prefixes = [c.split('.')[0] for c in cols if '.' in c]

    #get main likert scale questions (eg. Do you like?)
    counts = Counter(prefixes)
    questions = [q for q, count in counts.items() if count >= 2]
    tag_scores = {}

    #get expanding questions and their corresponding main question tags (eg. Do you like?.music)
    expanding_questions = questions[1:]
    main_questions = [c for c in cols if c.startswith(questions[0] + '.')]
    tags = [col.split('.', 1)[1] for col in main_questions]
    mapped_questions = dict(zip(expanding_questions, tags))

    # Assign scores to main questions and subcategories
    for question in main_questions:
        tag = question.split('.', 1)[1]
        answer = patient_data[question]
        score = answer_to_score.get(answer)
        tag_scores[tag] = {'score': score, 'subcategories': {}}

    for question in expanding_questions:
        # Get all columns that start with this question prefix
        relevant_cols = [c for c in cols if c.startswith(question + '.')]
        tags = [col.split('.', 1)[1] for col in relevant_cols]

        # Extract the answers for these columns
        relevant_answers = patient_data[relevant_cols].tolist()
        #convert values to scores using answer_to_score mapping
        relevant_answers = np.array([answer_to_score.get(ans, None) for ans in relevant_answers])

        category = mapped_questions[question]
        tag_scores[category]['subcategories'] = dict(zip(tags, relevant_answers.tolist()))

    return tag_scores

def process_video_scores(patient_data, database_path) -> pd.Series:
    """
    Process video scores from tag scores.
    """
    tag_scores = process_patient_data(patient_data)
    video_tags = pd.read_excel(database_path / "videos.xlsx")

    video_names = video_tags['Video Name'].tolist()
    videos_scored = {}
    for video in video_names:
        videos_scored[video] = []

        tags = video_tags.loc[video_tags['Video Name'] == video].iloc[:, 1:].values
        tags = tags[~pd.isna(tags)]
        main_tags = tag_scores.keys()
        for tag in tags:
            if tag in main_tags:
                videos_scored[video].append(tag_scores[tag]['score'])
            else:
                for main_tag in main_tags:
                    subcategories = tag_scores[main_tag]['subcategories']
                    if tag in subcategories.keys():
                        videos_scored[video].append(subcategories[tag])
                        break

    ranking = pd.Series(videos_scored).apply(lambda x: gmean(x))

    # shuffle videos, so videos with same score are not always in the same order
    ranking = ranking.sample(frac=1).sort_values(ascending=False)
    ranking = ranking.rank(ascending=False, method='first').astype(int)
    return ranking

if __name__ == "__main__":
    # Example usage
    sample_data = pd.read_excel('input/form_answers.xlsx')
    sample_data = sample_data.loc[sample_data['Vul uw identificatie nummer in, gekregen van de onderzoeker.'] == 1255]
    result = process_video_scores(sample_data, Path('test_database'))
    print(result)