import csv
import gzip
from ds_collection import ProbeHashMap
from indexing import Indexing


class Storage:
    def __init__(self, file_path="dataset.csv.gz"):
        self.file_path = file_path
        self.records = ProbeHashMap(cap=2097157)   # rating_id -> record, O(1) average
        self.index = Indexing()                    # all AVL trees live in indexing.py
        self.movies = ProbeHashMap(cap=8191)       # movie_id -> movie vertex (its OWN dict, not a rating record)
        self.movie_ids = []

    def load_data(self):
        with gzip.open(self.file_path, "rt") as f:
            reader = csv.reader(f)
            next(reader)
            for row in reader:
                rel_str = row[6].strip("[]")
                related = [int(x) for x in rel_str.split(",")] if rel_str.strip() else []
                self._add_to_indexes({
                    "rating_id": int(row[0]), "movie_id": int(row[1]), "title": row[2],
                    "release_year": int(row[3]), "genre": row[4], "rating": int(row[5]),
                    "related_movies": related})
        self._symmetrize_graph()    # only now are all movies known, so every edge can be checked

    def _symmetrize_graph(self):
        """Keep only edges between existing movies and store each one in both directions."""
        adj = {m: set(self.movies.get(m)["related_movies"]) for m in self.movie_ids}
        for m in self.movie_ids:
            for n in list(adj[m]):
                if n == m or n not in adj:
                    adj[m].discard(n)          # self-link or unknown movie
                else:
                    adj[n].add(m)              # make the edge symmetric
        for m in self.movie_ids:
            self.movies.get(m)["related_movies"] = sorted(adj[m])

    def _index_ratings(self, record):
        self.records.put(record["rating_id"], record)
        self.index.add(record)

    def _unindex_ratings(self, record):
        self.index.remove(record)

    def _link(self, a, b):
        va, vb = self.movies.get(a), self.movies.get(b)
        if va is None or vb is None or a == b:
            return
        if b not in va["related_movies"]:
            va["related_movies"].append(b)
        if a not in vb["related_movies"]:
            vb["related_movies"].append(a)

    def _add_to_indexes(self, record):
        mid = record["movie_id"]
        if self.movies.get(mid) is None:       # first rating of this movie
            self.movies.put(mid, {"movie_id": mid, "title": record["title"],
                                  "release_year": record["release_year"], "genre": record["genre"],
                                  "related_movies": [r for r in dict.fromkeys(record["related_movies"]) if r != mid]})
            self.movie_ids.append(mid)
        self._index_ratings(record)

    def get(self, rating_id):
        return self.records.get(rating_id)

    def insert(self, record):
        if self.records.get(record["rating_id"]) is not None:
            return False
        self._add_to_indexes(record)
        for r in record.get("related_movies", []):
            self._link(record["movie_id"], r)   
        return True

    def update(self, rating_id, new_year=None, new_rating=None, new_title=None, new_genre=None, new_related=None):
        record = self.records.get(rating_id)
        if record is None:
            return False
        self._unindex_ratings(record)     
        if new_year is not None:
            record["release_year"] = new_year
        if new_rating is not None:
            record["rating"] = new_rating
        if new_title is not None:
            record["title"] = new_title
        if new_genre is not None:
            record["genre"] = new_genre

        mid = record["movie_id"]
        vertex = self.movies.get(mid)
        if new_related is not None:
            clean = [r for r in dict.fromkeys(new_related) if r != mid and self.movies.get(r) is not None]
            for old in list(vertex["related_movies"]):
                if old not in clean:
                    nbr = self.movies.get(old)
                    if mid in nbr["related_movies"]:
                        nbr["related_movies"].remove(mid)
            vertex["related_movies"] = []
            for r in clean:
                self._link(mid, r)
            record["related_movies"] = list(vertex["related_movies"])
        vertex["release_year"], vertex["title"], vertex["genre"] = record["release_year"], record["title"], record["genre"]
        self._index_ratings(record)          
        return True

    def delete(self, rating_id):
        record = self.records.remove(rating_id)
        if record is None:
            return False
        self._unindex_ratings(record)
        return True

    def get_all_records(self):
        return list(self.records.values())

    def __len__(self):
        return len(self.records)

    @property
    def year_index(self):  
        return self.index.year_index

    @property
    def rating_index(self):
        return self.index.rating_index

    @property
    def movie_index(self):
        return self.index.movie_index

    def _fetch(self, ids):
        return [self.records.get(i) for i in ids]

    def range_by_year(self, start_year, end_year):
        return self._fetch(self.index.ids_by_year(start_year, end_year))

    def range_by_rating(self, min_rating, max_rating):
        return self._fetch(self.index.ids_by_rating(min_rating, max_rating))

    def ratings_of_movie(self, movie_id):
        """All rating records of one movie."""
        return self._fetch(self.index.ids_of_movie(movie_id))

    def range_by_movie_id(self, first_id, last_id):
        return self._fetch(self.index.ids_by_movie_range(first_id, last_id))
