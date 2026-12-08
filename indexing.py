from ds_collection import AVLTreeMap


class Indexing:
    """All AVL-tree indexes of the database.

    Every tree maps a key to a list of matching rating_ids (never to full records):
        year_index    release_year -> [rating_id, ...]
        rating_index  rating       -> [rating_id, ...]
        movie_index   movie_id     -> [rating_id, ...]   (all ratings of one movie)
    Records themselves live once, in Storage.records.
    """

    def __init__(self):
        self.year_index = AVLTreeMap()
        self.rating_index = AVLTreeMap()
        self.movie_index = AVLTreeMap()

    def _entries(self, record):
        """(tree, key) pairs under which this record is indexed."""
        return ((self.year_index, record["release_year"]),
                (self.rating_index, record["rating"]),
                (self.movie_index, record["movie_id"]))

    # ---------------------------------------------------------------- maintenance
    def add(self, record):
        """Index a record in every tree."""
        rid = record["rating_id"]
        for tree, key in self._entries(record):
            bucket = tree.get(key)
            if bucket is None:
                bucket = []
                tree.put(key, bucket)
            bucket.append(rid)

    def remove(self, record):
        """Remove a record from every tree (call BEFORE changing its fields)."""
        rid = record["rating_id"]
        for tree, key in self._entries(record):
            bucket = tree.get(key)
            if bucket is not None and rid in bucket:
                bucket.remove(rid)
                if not bucket:
                    tree.remove(key)       # no empty keys left in the tree

    # -------------------------------------------------------------------- queries
    @staticmethod
    def _range(tree, low, high):
        """rating_ids with low <= key <= high. sub_map excludes its upper bound, so use high + 1."""
        ids = []
        for entry in tree.sub_map(low, high + 1):
            ids.extend(entry.value)
        return ids

    def ids_by_year(self, start_year, end_year):
        return self._range(self.year_index, start_year, end_year)

    def ids_by_rating(self, min_rating, max_rating):
        return self._range(self.rating_index, min_rating, max_rating)

    def ids_by_movie_range(self, first_id, last_id):
        return self._range(self.movie_index, first_id, last_id)

    def ids_of_movie(self, movie_id):
        bucket = self.movie_index.get(movie_id)
        return list(bucket) if bucket else []
