# MiniDB - Movie Rating Mini-Database

An in-memory database for **1,000,209 movie ratings**, written in Python with custom data structures (`ProbeHashMap`, `AVLTreeMap`), a custom Merge Sort, and Breadth-First Search (`collections.deque`) over a movie similarity graph. It supports search, insertion, deletion, modification, range queries, graph operations, analytics, and an interactive Streamlit interface.

**Course:** DS115 - Data Structures / Algorithms in Data Science
**Author:** Irma Zohrabyan

---

## 1. Dataset

| Field | Type | Description |
|---|---|---|
| `rating_id` | integer | Unique ID of a single rating record (primary key) |
| `movie_id` | integer | Unique ID of the rated movie |
| `title` | text | Movie title (normalized: no release year, no trailing article) |
| `release_year` | integer | Year the movie was released |
| `genre` | categorical | Genres separated by `\|`, e.g. `Animation\|Comedy` |
| `rating` | integer | User rating on a 1 to 5 star scale |
| `related_movies` | list of integers | IDs of related movies forming undirected graph edges |

* **Records:** 1,000,209 (7 attributes per record).
* **Source:** MovieLens 1M ratings dataset (GroupLens Research, via Kaggle), prepared in Google Colab (with AI assistance, see report) and stored as `dataset.csv.gz`.
* **Graph data (`related_movies`):** <<FILL: where the related-movie edges came from and how they were built>>. On load, `Storage._symmetrize_graph()` removes self-links and edges to unknown movies and stores every edge in both directions, giving <<FILL: E>> undirected edges over <<FILL: V>> movies (average degree <<FILL: d>>). On insert/update, related IDs are validated and reverse edges are synchronized, so referential integrity and symmetry are preserved.

---

## 2. Project Structure

```text
movie-rating-minidb/
  app.py                Streamlit user interface (entry point)
  storage.py            Storage: primary hash map, movie vertices, CRUD, range-query access
  indexing.py           Indexing: AVL indexes on release_year, rating, movie_id
  query_engine.py       QueryEngine: title/genre search, range filters, custom merge sort
  analytics.py          Analytics: running statistics, top-10 lists, matplotlib charts
  graph.py              MovieGraph: related-movies graph (three-color BFS, shortest path)
  ds_collection.py      Data structures library (ProbeHashMap, AVLTreeMap, etc.)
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

On startup, `init_system(version="v6")` loads all 1,000,209 records into memory and builds the primary, range, text, categorical, and graph indexes plus the running analytics totals. The loaded state is cached with `@st.cache_resource` so later interactions run immediately. If you modify backend files, increment the `version` argument in `init_system()` at the top of `app.py` to refresh the cache.

---

## 4. Features (Tabs of the Interface)

1. **Search & Filter**
   * Search by full movie title (without the year, e.g., `Toy Story`)
   * Filter by genre (e.g., `Action`, `Comedy`, `Drama`)
   * Range query by release year using `AVLTreeMap`
   * Range query by star rating (1-5) using `AVLTreeMap`
   * Sort results by `rating`, `release_year`, or `title` using custom Merge Sort, and choose how many results to display (default 50, maximum = total matched)
2. **CRUD Operations**
   * **Get** a record by `rating_id`
   * **Insert** a new record (validates that `rating_id` is unique; related-movie links are created in both directions)
   * **Update** `release_year`, `rating`, `title`, `genre`, and `related_movies` (itemized summary of changes; bidirectional graph links stay synchronized)
   * **Delete** a record by `rating_id`
3. **Analytics & Charts**
   * Average, median, minimum, and maximum rating across the dataset
   * Top 10 most rated movies and Top 10 highest rated movies (only movies with at least 100 ratings)
   * Charts: rating distribution pie chart, movie average rating histogram, popularity vs. average rating scatter plot, top 10 most rated movies bar chart
4. **Related Movies (Graph)**
   * Reachability: all movies within $N$ hops of a starting `movie_id` via BFS
   * Shortest path: minimum-hop chain of related movies between two movie IDs

---

## 5. System Design

* **Primary Storage:** `ProbeHashMap` (open addressing, linear probing) maps `rating_id -> record` in $O(1)$ average time. Initial capacity `2,097,157` is more than double the 1,000,209 records, keeping the load factor below $0.5$.
* **Range Indexes:** `AVLTreeMap` indexes (in `indexing.py`) on `release_year`, `rating`, and `movie_id`, each mapping a key to a list of matching `rating_id`s. Sorted keys let range queries visit only keys inside the requested interval.
* **Text & Categorical Indexes:** `QueryEngine` keeps two `ProbeHashMap` inverted indexes (`title -> rating_ids`, `genre -> rating_ids`) for $O(1)$ average lookup.
* **Sorting:** Custom recursive Merge Sort (`QueryEngine.sort_by`), $O(m \log m)$ worst case. Sort keys are computed once per record, and the sort is stable.
* **Graph:** Each distinct movie is a vertex stored in a `ProbeHashMap` keyed on `movie_id` (separate from rating records). `related_movies` lists are undirected edges. Three-color BFS (`collections.deque`) computes $N$-hop reachability and shortest paths in $O(V + E)$.
* **Analytics:** `Analytics` keeps running totals (star counts 1-5, and per-movie count and sum), built once in $O(R)$ at startup.
* **Consistency (incremental updates):** Insert, update, and delete update every structure in place: the primary map, AVL indexes, title/genre indexes (`QueryEngine.add_record` / `remove_record`), graph links (`Storage._link`), and analytics totals (`add_record` / `remove_record` / `update_record`). Nothing is rebuilt from scratch, and all tabs reflect the new state immediately.

---

## 6. Time & Space Complexity

Let $R = 1,000,209$ ratings, $M$ = distinct movies, $K$ = distinct keys in an AVL index ($\approx 80$ release years, or $5$ star ratings), $m$ = matched records, $L$ = length of one AVL bucket list, $L_t$, $L_g$ = lengths of the title / genre id lists, $V$ = graph vertices, $E$ = graph edges, $r$ = related movies in one record, $d$ = average vertex degree, $k = 10$.

| Operation | Time Complexity |
|---|---|
| Initial load & index build | $O(R \log K + V + E)$ |
| Get by `rating_id` | $O(1)$ average |
| Insert record | $O(\log K + r \cdot d)$ (hash put, AVL add, $O(1)$ title/genre/analytics updates, link checks) |
| Delete record | $O(L + \log K + L_t + L_g)$ |
| Update record | $O(L + \log K + L_t + L_g)$, plus graph relinking if `related_movies` changes |
| Range query by year or rating | $O(\log K + m)$ |
| Search by title / genre | $O(1)$ average $+ O(m)$ |
| Sort query results | $O(m \log m)$ |
| Summary statistics (`min`, `max`, `average`, `median`) | $O(1)$ per query (5 star buckets); $O(R)$ once at startup |
| Per-movie statistics | $O(M)$ |
| Top-10 rankings | $O(M \times k)$ |
| BFS within $N$ hops / shortest path | $O(V + E)$ |

Space is $O(R)$ for primary storage and secondary indexes (which hold only integer `rating_id`s), $O(M)$ for the analytics totals, and $O(V + E)$ for the graph. Explanations and live outputs are in `Technical Report.pdf`.

---

## 7. Known Limitations

* Title search uses exact normalized title matching, not substring or prefix matching.
* Removing a `rating_id` from an AVL bucket or a title/genre list is $O(L)$, because buckets are Python lists rather than hash sets.
* Deleting a movie's last rating removes the rating, but the movie vertex stays in the graph (it is excluded from analytics because its count is 0).
* Updating `title` or `genre` on one rating changes the movie's vertex and the shared analytics title, but other rating records of that movie keep their old values.
* During loading, `_symmetrize_graph` uses temporary built-in Python `set`/`dict` objects; all long-lived indexes use the custom structures.
