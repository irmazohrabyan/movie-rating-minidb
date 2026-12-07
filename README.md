# MiniDB - Movie Rating Mini-Database

An in-memory database for **1,000,209 movie ratings**, written in pure Python with custom data structures (`ProbeHashMap`, `AVLTreeMap`), custom Merge Sort, and Breadth-First Search (`collections.deque`) over a movie similarity graph. It supports search, insertion, deletion, modification, range queries, graph operations, analytics, and an interactive Streamlit interface.

**Course:** DS115 - Data Structures / Algorithms in Data Science  
**Author:** Irma Zohrabyan

---

## 1. Dataset

| Field | Type | Description |
|---|---|---|
| `rating_id` | integer | Unique ID of a single rating record (primary key) |
| `movie_id` | integer | Unique ID of the rated movie |
| `title` | text | Movie title |
| `release_year` | integer | Year the movie was released |
| `genre` | categorical | Genres separated by `\|`, e.g. `Animation\|Comedy` |
| `rating` | integer | User rating on a 1 to 5 star scale |
| `related_movies` | list of integers | IDs of related movies forming undirected graph edges |

* **Records:** 1,000,209 (7 attributes per record).
* **Source:** MovieLens 1M ratings dataset (GroupLens Research, sourced via Kaggle), prepared in Google Colab and stored as `dataset.csv.gz`.
* **Graph data (`related_movies`):** related_movies edges come from the original dataset, an. Its movie IDs were matched to MovieLens movie_ids, [N] unmatched movies were dropped, and edges were made bidirectional with self-links removed, giving [E] edges (average degree [d]). Edges are validated on insert/update to guarantee referential integrity..

---

## 2. Project Structure

```text
movie-rating-minidb/
  app.py                Streamlit user interface (entry point)
  storage.py            Storage: raw records + primary and AVL indexes
  query_engine.py       QueryEngine: title/genre search, range filters, custom merge sort
  analytics.py          Analytics: summary statistics, top-10 lists, matplotlib charts
  graph.py              MovieGraph: related-movies graph (three-color BFS, shortest path)
  ds_collection.py      Data structures library (ProbeHashMap, AVLTreeMap, trees, maps, etc.)
  dataset.csv.gz        Prepared MovieLens 1M dataset
  requirements.txt      Python dependencies (streamlit, matplotlib)
  README.md             Project documentation
  Technical Report.pdf  DS115 Technical Report
```

---

## 3. How to Run

```bash
pip install -r requirements.txt
streamlit run app.py
```

On startup, `init_system(version="v6")` loads all 1,000,209 records into memory and builds the primary, range, text, categorical, and graph indexes. The loaded state is cached with `@st.cache_resource` so subsequent interactions run immediately. If you modify backend files, increment the `version` argument in `init_system()` at the top of `app.py` to refresh the cache.

---

## 4. Features (Tabs of the Interface)

1. **Search & Filter**
   * Search by full movie title (without the year, e.g., `Toy Story`)
   * Filter by genre (e.g., `Action`, `Comedy`, `Drama`)
   * Range query by release year using `AVLTreeMap`
   * Range query by star rating (1–5) using `AVLTreeMap`
   * Sort results by `rating`, `release_year`, or `title` using custom Merge Sort, and choose how many results to display (default 50, maximum = total matched)
2. **CRUD Operations**
   * **Get** a record by `rating_id`
   * **Insert** a new record (validates that `rating_id` is unique and all `related_movies` IDs exist in the database)
   * **Update** `release_year`, `rating`, `title`, `genre`, and `related_movies` (displays an itemized summary of changes and keeps bidirectional graph links synchronized)
   * **Delete** a record by `rating_id`
3. **Analytics & Charts**
   * Average, median, minimum, and maximum rating across the dataset
   * Top 10 most rated movies and Top 10 highest rated movies (filtered to movies with at least 100 ratings)
   * Visualizations: rating distribution pie chart, movie average rating histogram, popularity vs. average rating scatter plot, and top 10 most rated movies horizontal bar chart
4. **Related Movies (Graph)**
   * Reachability traversal: discover all movies within $N$ hops of a starting `movie_id` via BFS
   * Shortest path: find the minimum-hop chain of related movies between two movie IDs

---

## 5. System Design

* **Primary Storage & Index:** `ProbeHashMap` (open addressing with linear probing) maps `rating_id -> record` in $O(1)$ average time. Its initial capacity (`2,097,157`) is more than double the 1,000,209 records to keep the load factor below $0.5$.
* **Range Indexes:** Two `AVLTreeMap` instances—one keyed on `release_year` and one on `rating`—each mapping a key to a list of matching `rating_id`s. Self-balancing binary search trees keep keys in sorted order so range queries traverse only the keys within the requested interval.
* **Text & Categorical Indexes:** `QueryEngine` maintains two `ProbeHashMap` inverted indexes (`title -> rating_ids` and `genre -> rating_ids`) for $O(1)$ average lookup.
* **Sorting:** Custom recursive Merge Sort (`QueryEngine.sort_by`) guaranteeing $O(m \log m)$ worst-case time.
* **Graph:** Distinct movies form vertices (`ProbeHashMap` keyed on `movie_id`), `related_movies` lists form undirected edges, and three-color BFS (`collections.deque`) computes $N$-hop reachability and shortest paths in $O(V + E)$ time.
* **Consistency:** After an insert, update, or delete, the text/genre indexes, graph, and analytics are refreshed so all tabs reflect the updated state.

---

## 6. Time & Space Complexity

Let $R = 1,000,209$ ratings, $M$ = distinct movies, $K$ = distinct keys in an AVL index ($\approx 80$ release years or $5$ star ratings), $m$ = number of matched records, $L$ = length of a single AVL bucket list, $V$ = graph vertices, $E$ = graph edges, and $k = 10$.

| Operation | Time Complexity |
|---|---|
| Get by `rating_id` | $O(1)$ average |
| Insert record | $O(\log K)$ |
| Delete / Update record | $O(L + \log K)$ |
| Range query by year or rating | $O(\log K + m)$ |
| Search by title / genre | $O(1)$ average $+ O(m)$ |
| Sort query results | $O(m \log m)$ |
| Summary statistics (`min`, `max`, `average`, `median`) | $O(R)$ |
| Top-10 rankings | $O(R + M \times k)$ |
| BFS within $N$ hops / shortest path | $O(V + E)$ |

Space complexity is $O(R)$ for primary storage and secondary indexes (which store only integer `rating_id` references), and $O(V + E)$ for the movie similarity graph. Full complexity explanations and live test outputs are available in `Technical Report.pdf`.

---

## 7. Known Limitations

* Title search performs exact normalized title matching rather than substring or prefix matching.
* Removing a `rating_id` from an AVL index bucket list runs in $O(L)$ because buckets are stored as Python lists rather than hash sets.
* Helper indexes (title/genre maps, graph, and analytics) are rebuilt in $O(R)$ after write operations.
