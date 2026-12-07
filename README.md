# MiniDB - Movie Rating Mini-Database

An in-memory database for **1,000,209 movie ratings**, written in pure Python with
its own data structures (hash map with probing, AVL tree, queues/stacks).
It supports search, insertion, deletion, modification, range queries, graph
operations (related movies), analytics, and a small Streamlit interface.

Course: DS115 - Data Structures/Algorithms in Data Science
Author: **Irma Zohrabyan**

---

## 1. Dataset

| Field | Type | Description |
|---|---|---|
| `rating_id` | integer | unique id of one rating (primary key) |
| `movie_id` | integer | id of the rated movie |
| `title` | text | movie title |
| `release_year` | integer | year the movie was released |
| `genre` | categorical | genres separated by `\|`, e.g. `Animation\|Comedy` |
| `rating` | integer | stars from 1 to 5 |
| `related_movies` | list of integers | ids of related movies (the graph edges) |

* **Records:** 1,000,209 (7 attributes per record).
* **Source:** MovieLens 1M ratings (GroupLens), file `dataset.csv.gz`.
* **Graph data:** **(related_movies): Synthetic bidirectional movie-similarity edges assigned across catalog movie IDs during dataset preparation and validated on insert/update to guarantee referential integrity.**

## 2. Project structure

```
project/
  app.py             Streamlit user interface (entry point)
  storage.py         Storage: raw records + primary and AVL indexes
  query_engine.py    QueryEngine: title/genre search, range filters, merge sort
  analytics.py       Analytics: statistics, top-10 lists, charts
  graph.py           MovieGraph: related-movies graph (BFS, shortest path)
  ds_collection.py   Data structures: ProbeHashMap, AVLTreeMap, queues, stacks, ...
  dataset.csv.gz     the dataset
  README.md
  report.pdf
```

This follows the suggested layout of the project description:
`storage.py` = storage, `ds_collection.py` = indexing structures,
`graph.py` = graph, `query_engine.py` = query engine, `app.py` = UI.

## 3. How to run

```bash
pip install streamlit matplotlib
streamlit run app.py
```

The first start loads all records into memory and builds the indexes, which takes
a while. After that the system stays in memory (`st.cache_resource`) and every
click is fast. If you change a backend file, change `CODE_VERSION` at the top of
`app.py` so the cache is refreshed.

## 4. Features (tabs of the interface)

1. **Search & Filter**
   * search by full movie title (without the year, e.g. `Toy Story`)
   * filter by genre
   * range query by release year (AVL tree)
   * range query by rating (AVL tree)
   * sort the results by rating, year or title, and choose how many to show
     (default 50, maximum = number found)
2. **CRUD Operations**
   * **Get** a record by `rating_id`
   * **Insert** a new record (checks that the id is free and that all related movie ids exist)
   * **Update** year, rating, title, genre and related movies (shows exactly what changed)
   * **Delete** a record
3. **Analytics & Charts**
   * average, median, minimum and maximum rating
   * top 10 most rated movies and top 10 best rated movies (at least 100 ratings)
   * charts: rating pie chart, histogram of movie averages, popularity vs. average
     rating (scatter plot), top 10 most rated movies (bar chart)
4. **Related Movies (Graph)**
   * breadth-first traversal: all movies within N hops of a movie
   * shortest path (fewest links) between two movies

## 5. System design

* **Primary index:** `ProbeHashMap` (open addressing, linear probing) maps
  `rating_id -> record`, so lookups, inserts and deletes by id are O(1) on average.
  Its capacity (2,097,157) is about twice the number of records.
* **Range indexes:** two `AVLTreeMap`s, one on `release_year` and one on `rating`.
  Each key holds the list of `rating_id`s with that value. A self-balancing tree keeps
  the keys sorted, so a range query only walks the part of the tree inside the range.
* **Text indexes:** `QueryEngine` builds two hash maps, `title -> rating_ids` and
  `genre -> rating_ids`, for O(1) average lookup.
* **Sorting:** a merge sort written for this project (`QueryEngine.sort_by`).
* **Graph:** every movie is a node, `related_movies` gives the edges, and BFS is used
  for traversal and for shortest paths (the graph is unweighted).
* **Consistency:** after an insert, update or delete the title/genre indexes, the graph
  and the analytics are rebuilt so that all views show the same data.

## 6. Time complexity

R = number of ratings (about 10^6), M = number of movies, K = number of distinct keys
in an AVL index (about 80 years, 5 ratings), m = size of a result,
L = length of one id list in an AVL index, V = nodes and E = edges of the graph.

| Operation | Time |
|---|---|
| Get by `rating_id` | O(1) average |
| Insert | O(log K) |
| Delete / Update | O(L + log K) |
| Range query by year or rating | O(log K + m) |
| Search by title / genre | O(1) average + O(m) |
| Sort a result | O(m log m) |
| Statistics (min, max, average, median) | O(R) |
| Top-10 lists | O(R + M*k), k = 10 |
| BFS within N hops / shortest path | O(V + E) |

Space is O(R) for the records and every index, and O(V + E) for the graph.
More detail is in `report.pdf`.

## 7. Known limitations

* Title search matches the exact title only (not part of a title).
* Removing an id from an index list is O(L), because the lists are plain Python lists.
* Title/genre indexes, graph and analytics are rebuilt after every modification (O(R)).
