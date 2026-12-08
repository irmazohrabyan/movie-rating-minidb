from ds_collection import ProbeHashMap

class QueryEngine:
    def __init__(self, storage):
        self.storage = storage
        self.title_index = ProbeHashMap(cap=8191) # Number of movies
        self.genre_index = ProbeHashMap(cap=37)

        for record in self.storage.get_all_records():
            self.add_record(record)

    def add_record(self, record):
        """Add one record to the title and genre indexes: O(1) average (no rebuild needed)."""
        rating_id = record["rating_id"]

        title = record["title"].lower()
        id_list = self.title_index.get(title)
        if id_list is None:
            id_list = []
            self.title_index.put(title, id_list)
        id_list.append(rating_id)

        for genre in record["genre"].lower().split("|"):
            id_list = self.genre_index.get(genre)
            if id_list is None:
                id_list = []
                self.genre_index.put(genre, id_list)
            id_list.append(rating_id)

    def search_by_title(self, word):
        word = word.lower()
        answer = []

        id_list = self.title_index.get(word)
        if id_list is None:
            id_list = []

        for id in id_list:
            answer.append(self.storage.get(id))
        return answer

    def filter_by_genre(self, genre):
        genre = genre.lower().strip()
        answer = []

        id_list = self.genre_index.get(genre)
        if id_list is None:
            id_list = []

        for id in id_list:
            answer.append(self.storage.get(id))

        return answer

    def filter_by_year(self, start, end):
        return self.storage.range_by_year(start, end)

    def filter_by_rating(self, min_r, max_r):
        return self.storage.range_by_rating(min_r, max_r)

    def _merge_sort(self, S: list, reverse: bool) -> None:
        # S is a list of (sort_value, record) pairs; sorted in place by sort_value
        n = len(S)
        if n < 2:
            return

        mid = n // 2
        S1 = S[:mid]
        S2 = S[mid:]

        self._merge_sort(S1, reverse)
        self._merge_sort(S2, reverse)

        self._merge(S1, S2, S, reverse)

    def _merge(self, S1: list, S2: list, S: list, reverse: bool) -> None:
        i = j = 0
        while i + j < len(S):
            if j == len(S2):
                S[i + j] = S1[i]
                i += 1
            elif i < len(S1):
                take_left = S1[i][0] >= S2[j][0] if reverse else S1[i][0] <= S2[j][0]
                if take_left:
                    S[i + j] = S1[i]
                    i += 1
                else:
                    S[i + j] = S2[j]
                    j += 1
            else:
                S[i + j] = S2[j]
                j += 1

    def sort_by(self, records, key="rating", reverse=True):
        """Merge sort. `key` is a field name (e.g. "rating") or a function record -> value."""
        key_function = key if callable(key) else (lambda record: record[key])
        pairs = [(key_function(record), record) for record in records]   # compute each sort value once
        self._merge_sort(pairs, reverse)
        return [pair[1] for pair in pairs]
