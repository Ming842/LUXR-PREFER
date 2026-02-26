import os
from tqdm import tqdm
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn import metrics
from config import DATABASE_FOLDER, MAX_SIZE
from typing import Counter
import numpy as np
import pandas as pd
from scipy.stats import gmean

def process_validation_data(data) -> dict:
    #find column index of column with "I prefer to look at/listen to" in the name and keep only those columns
    columns = data.columns.tolist()
    columns = [col for col in columns if 'I prefer to look at' in str(col) or 'I prefer to listen to' in str(col)]
    data_scores = data[columns]

    answers = ['Helemaal mee oneens',
                'Oneens',
                'Neutraal',
                'Eens',
                'Helemaal mee eens'] # Dutch Likert scale answers
    answer_score = [0.01,
                    0.25,
                    1,
                    1.5,
                    2] # Corresponding scores
    answer_to_score = dict(zip(answers, answer_score)) # Mapping answers to scores

    #find columns with I prefer to look at/listen to:
    prefixes = [c.split('-', 1)[0] for c in columns if '-' in c]

    #get main likert scale questions (eg. Do you like?)
    counts = Counter(prefixes)
    questions = [q for q, count in counts.items() if count >= 2]
    tag_scores = {}

    expanding_questions = questions[1:]
    main_questions = [c for c in columns if c.startswith(questions[0] + '-')]
    tags = [col.split('-', 1)[1] for col in main_questions]
    tags = [translate_tag(tag) for tag in tags]
    mapped_questions = dict(zip(expanding_questions, tags))

    #get amount of rows in data
    for index, row in data_scores.iterrows():
        tag_scores[index] = {}
        # Assign scores to main questions and subcategories
        for question in main_questions:
            tag = question.split('-', 1)[1]
            tag = translate_tag(tag)
            answer = row[question]
            score = answer_to_score.get(answer)
            tag_scores[index][tag] = {'score': score, 'subcategories': {}}

        for question in expanding_questions:
            # Get all columns that start with this question prefix
            relevant_cols = [c for c in columns if c.startswith(question + '-')]
            tags = [col.split('-', 1)[1] for col in relevant_cols]
            tags = [translate_tag(tag) for tag in tags]
            # Extract the answers for these columns
            relevant_answers = row[relevant_cols].tolist()
            #convert values to scores using answer_to_score mapping
            relevant_answers = np.array([answer_to_score.get(ans, None) for ans in relevant_answers])

            category = mapped_questions[question]
            tag_scores[index][category]['subcategories'] = dict(zip(tags, relevant_answers.tolist()))

    data_preferred = data.iloc[:, :43]  # Select first 43 columns
    data_disliked = data.iloc[:, 43:86]  # Select columns from index 43 onward

    top_10_liked = get_top_10_labels(data_preferred)
    top_10_disliked  = get_top_10_labels(data_disliked)
    return tag_scores, top_10_liked, top_10_disliked


def get_top_10_labels(data):
    df = data.copy()
    # clean up column names
    df.columns = [col.split(' - ')[-1].strip() for col in df.columns]

    def _extract_row_labels(row):
        # Sort values ascending (1, 2, 3...) to get top ranks first
        sorted_row = row.sort_values()
        # Take the index (label names) of the first 10 items
        return sorted_row.index[:10].tolist()
    # 3. Apply the function to every row
    # axis=1 means apply to rows
    top_labels_series = df.apply(_extract_row_labels, axis=1)

    # 4. Convert the result into a new DataFrame with clear column names
    results_df = pd.DataFrame(
        top_labels_series.tolist(),
        columns=[f'Rank {i+1}' for i in range(10)]
    )

    return results_df


def get_ranked_videos_by_entry(df):
    """
    Transforms a DataFrame of scores (Videos as rows, Entries as cols) into ranked names.
    Input df: index=Video Names, cols=Entry IDs. Values=Rank (1.0 = best).
    Returns df: index=Entry IDs, cols=['Rank 1', ...]. Values=Video Names.
    """
    # 1. Transpose: Rows become Entries
    df_t = df.transpose()

    # 2. Get sorted index (video names) for each row based on rank values
    ranked_data = [row.sort_values().index.tolist() for _, row in df_t.iterrows()]

    # 3. Create DataFrame
    return pd.DataFrame(
        ranked_data,
        index=df_t.index,
        columns=[f"Rank {i+1}" for i in range(df.shape[0])]
    )


def translate_tag(tag):
    """
    Translate a single tag from English to Dutch using the provided translation dictionary.
    Returns:
        str: The Dutch translation of the tag, or the original tag if no translation is available.
    """

    translation_dict = {
    # Music categories
    "Music": "Muziek",
    "Classical music": "Klassieke muziek",
    "Rock music": "Rock muziek",
    "Indie music": "Indie muziek",
    "Pop music": "Pop muziek",
    "Blues music": "Blues muziek",
    "Dutch music": "Nederlandstalige muziek",
    "Relaxing music": "Relaxerende muziek",

    # Nature environment
    "Nature environment": "Natuur omgeving",
    "Beaches and the sea": "Stranden en de zee",
    "Forests": "Bossen",
    "Pastures": "Weiland",
    "Lakes": "Meren",
    "Animals": "Dieren",
    "Nature outside the Netherlands": "Buitenlandse natuur",
    "Flowers": "Bloemen",

    # Urban environment
    "Urban environment": "Stedelijke omgeving",
    "Cities outside the Netherlands": "Buitenlandse steden",
    "Port cities": "Haven steden",
    "Canals": "Grachten",
    "Landmarks": "Bezienswaardigheden",

    # Museums
    "Musea": "Musea",
    "Classical Art": "Klassieke kunst",
    "Contemporary Art": "Hedendaagse kunst",
    "Science and technology": "Wetenschap & techniek",
    "Nature and Botanica (plants)": "Natuur en botanica (planten)"
}
    return translation_dict.get(tag.strip(),tag)


def set_size_limit(video_preference, database_folder):
    """
    Limit total size of selected videos to 1000MB by trimming preferences.
    """
    preferences = video_preference.copy().index.tolist()
    cumulative_size = 0
    for video_id in preferences:
        total_folder_size = 0
        source_path = os.path.join(database_folder, str(video_id))
        for root, _, files in os.walk(source_path):
            for f in files:
                total_folder_size += (os.path.getsize(os.path.join(root, f)))/1024/1024 # in MB
        cumulative_size += total_folder_size
        videos_to_keep = preferences.index(video_id) + 1
        if cumulative_size >= MAX_SIZE:  # 1000MB limit
            # print(f"Size limit reached. Keeping top {videos_to_keep-1} videos.\n",
            #       f"Cumulative size: {cumulative_size} MB\n",
            #       f"Last video name and size: {video_id} and {round(total_folder_size, 1)} MB")
            return video_preference[:videos_to_keep-1]
    return video_preference

def process_video_scores(tag_scores, database_path) -> pd.Series:
    """
    Process video scores from tag scores.
    """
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
    ranking = ranking.rank(ascending=False, method='first')

    return ranking

def aggregate_and_plot_stats(counter_dict, n_iterations, title, top_n=10, save_path=None):
    """
    Transforms {Iteration: Counter} into Mean/SD stats and plots them.
    """
    # 1. Identify all unique videos across all iterations
    all_videos = set()
    for i in range(1, n_iterations + 1):
        all_videos.update(counter_dict[i].keys())
    
    # 2. Build a list of counts for each video (filling 0s for missing iterations)
    video_stats = []
    
    for video in all_videos:
        counts = []
        for i in range(1, n_iterations + 1):
            # Get count for this iteration, default to 0 if video not present
            c = counter_dict[i].get(video, 0)
            counts.append(c)
        
        # Calculate stats
        mean_val = np.mean(counts)
        sd_val = np.std(counts, ddof=1) # Sample standard deviation
        video_stats.append((video, mean_val, sd_val))
    
    # 3. Sort by Mean (descending) and take top N
    video_stats.sort(key=lambda x: x[1], reverse=True)
    top_data = video_stats[:top_n]
    
    if not top_data:
        print(f"No data to plot for {title}")
        return

    # 4. Unpack data for plotting
    labels = [x[0] for x in top_data]
    means = np.array([x[1] for x in top_data])
    sds = np.array([x[2] for x in top_data])

    # 5. Handle "SD cannot be below 0" visual constraint
    # We use asymmetric error bars. 
    # Lower error is min(mean, sd) so the bar never dips below 0 on the X-axis.
    lower_errors = np.minimum(means, sds)
    upper_errors = sds
    asymmetric_errors = [lower_errors, upper_errors]

    # 6. Plotting
    sns.set_context("paper")
    sns.set_style("whitegrid")
    
    fig, ax = plt.subplots(figsize=(10, 6))
    
    y_pos = np.arange(len(labels))
    
    # Plot bars with asymmetric error bars
    ax.barh(y_pos, means, xerr=asymmetric_errors, align='center', 
            alpha=0.7, color=sns.color_palette("muted")[0], ecolor='black', capsize=5)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels)
    ax.invert_yaxis()  # Best on top
    ax.tick_params(axis='both', labelsize=12)

    ax.set_xlabel('Mean Occurrences per Iteration', fontsize=12)
    ax.set_title(title, fontsize=14, pad=15)
    
    plt.tight_layout()
    if save_path:
        plt.savefig(save_path, dpi=300)
    plt.show()


def calculate_top_k_overlap(ranked_list_pred, set_truth, k=30):
    top_k_pred = set(ranked_list_pred[:k])
    overlap = top_k_pred.intersection(set_truth)
    if len(set_truth) == 0:
        return 0.0, set()
    return len(overlap) / len(set_truth), set_truth - overlap

def barplot_counter(counter, title, top_n=20, save_path=None):
    # Get top_n most frequent (item, count) tuples
    pairs = counter.most_common(top_n)
    labels = [p[0] for p in pairs]
    counts = [p[1] for p in pairs]

    # Reverse to put largest on top
    labels = labels[::-1]
    counts = counts[::-1]

    fig, ax = plt.subplots(figsize=(8, max(6, top_n * 0.3)))
    sns.barplot(x=counts, y=labels, ax=ax, orient='h')

    ax.set_title(title, fontsize=14, pad=15)
    ax.set_xlabel("Count", fontsize=12)
    ax.set_ylabel("Item", fontsize=12)
    ax.tick_params(axis='both', labelsize=12)
    # Check if max(counts) > 0 to avoid division by zero in range
    if max(counts) > 0:
        step = max(1, max(counts) // 5)
        ax.set_xticks(range(0, max(counts) + 1, step))
    else:
        ax.set_xticks([0, 1])

    plt.tight_layout()
    plt.savefig(save_path) if save_path else None
    plt.show()


# --- Main Execution Block ---

data = pd.read_excel('resources/validation_results/validation_answers.xlsx')
#set column name to first row and drop first row
data.columns = data.iloc[0]
data = data.drop(data.index[0])

# Prepare storage for multiple runs
n_iterations = 1000
num_entries = len(data)  # Assuming data rows correspond to entries
score_overlap = {i+1: [] for i in range(num_entries)}
score_overlap_disliked = {i+1: [] for i in range(num_entries)}
liked_counter = {i+1: Counter() for i in range(n_iterations)}
disliked_counter = {i+1: Counter() for i in range(n_iterations)}

# Pre-calculate validation data once if it doesn't change per iteration
# If process_validation_data has no randomness, call it once outside the loop
tag_scores, top_10_liked, top_10_disliked = process_validation_data(data)

print(f"Starting simulation with {n_iterations} iterations...")

for x in tqdm(range(n_iterations)):
    ranking = {}

    # Process scores for each participant (entry)
    for key in tag_scores.keys():
        ranking[key] = process_video_scores(tag_scores[key], DATABASE_FOLDER)

    ranking_df = pd.DataFrame(ranking)
    ranking_df = get_ranked_videos_by_entry(ranking_df)

    for i in range(len(ranking_df)):
        # Calculate Overlap for Liked Videos
        overlap_score, missed_liked = calculate_top_k_overlap(
            ranking_df.iloc[i,:], 
            set(top_10_liked.iloc[i,:]),
            k=30
        )

        # Calculate Overlap for Disliked Videos (Error)
        overlap_score_disliked, missed_disliked = calculate_top_k_overlap(
            ranking_df.iloc[i,:],
            set(top_10_disliked.iloc[i,:]),
            k=30
        )

        # Store raw scores for statistical analysis later
        score_overlap[i+1].append(overlap_score)
        score_overlap_disliked[i+1].append(overlap_score_disliked)

        # Update counters for qualitative analysis
        liked_counter[x+1].update(missed_liked)
        disliked_counter[x+1].update(missed_disliked)

# --- Statistical Analysis ---

print("\n--- Statistical Analysis (Mean, SD, 95% CI) ---")
stats_results = []

for entry_id in score_overlap.keys():
    # Liked Scores Analysis
    liked_scores = np.array(score_overlap[entry_id])
    mean_liked = np.mean(liked_scores)
    std_liked = np.std(liked_scores, ddof=1)
    # 95% CI using percentiles (robust for bounded data)
    ci_liked_lower = np.percentile(liked_scores, 2.5)
    ci_liked_upper = np.percentile(liked_scores, 97.5)

    # Disliked Scores Analysis
    disliked_scores = np.array(score_overlap_disliked[entry_id])
    mean_disliked = np.mean(disliked_scores)
    std_disliked = np.std(disliked_scores, ddof=1)
    ci_disliked_lower = np.percentile(disliked_scores, 2.5)
    ci_disliked_upper = np.percentile(disliked_scores, 97.5)

    stats_results.append({
        'Entry': entry_id,
        'Mean_Liked': mean_liked,
        'SD_Liked': std_liked,
        'CI_Liked_95': f"[{ci_liked_lower:.2f}, {ci_liked_upper:.2f}]",
        'Mean_Disliked': mean_disliked,
        'SD_Disliked': std_disliked,
        'CI_Disliked_95': f"[{ci_disliked_lower:.2f}, {ci_disliked_upper:.2f}]"
    })

# Convert to DataFrame for nice printing/saving
stats_df = pd.DataFrame(stats_results)
print(stats_df)

# Calculate Global Averages
global_mean_liked = np.mean([r['Mean_Liked'] for r in stats_results])
global_mean_disliked = np.mean([r['Mean_Disliked'] for r in stats_results])

print(f"\nGlobal Mean Overlap Liked: {global_mean_liked:.3f}")
print(f"Global Mean Overlap Disliked: {global_mean_disliked:.3f}")

# Save detailed stats to Excel
stats_df.to_excel('resources/validation_results/detailed_stats.xlsx', index=False)

# --- Visualization ---

# Set seaborn paper style
sns.set_context("paper")
sns.set_style("whitegrid")

# Save score dicts 
np.save('resources/validation_results/score_overlap.npy', score_overlap)
np.save('resources/validation_results/score_overlap_disliked.npy', score_overlap_disliked)

# Use the new function to plot Mean + SD
aggregate_and_plot_stats(
    liked_counter, 
    n_iterations, 
    "Missed Liked Videos (Mean ± SD)", 
    top_n=10, 
    save_path='resources/validation_results/liked_overlap_stats.png'
)

aggregate_and_plot_stats(
    disliked_counter, 
    n_iterations, 
    "Included Disliked Videos (Mean ± SD)", 
    top_n=10, 
    save_path='resources/validation_results/disliked_overlap_stats.png'
)
