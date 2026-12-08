
import matplotlib.pyplot as plt


class Analytics:
    def __init__(self, storage, query_engine):
        self.storage = storage
        self.qe = query_engine
        # running totals, built once in O(R) and then updated in O(1) per inserted record
        self.counts = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        self.movies = {}   # movie_id -> {"title", "count", "sum"}
        for r in self.storage.get_all_records():
            self.add_record(r)

    def add_record(self, r):
        """Include one new rating in the statistics: O(1)."""
        self.counts[r["rating"]] += 1
        m = self.movies.get(r["movie_id"])
        if m is None:
            m = {"title": r["title"], "count": 0, "sum": 0}
            self.movies[r["movie_id"]] = m
        m["count"] += 1
        m["sum"] += r["rating"]

    def remove_record(self, r):
        """Take one deleted rating out of the statistics: O(1)."""
        self.counts[r["rating"]] -= 1
        m = self.movies[r["movie_id"]]
        m["count"] -= 1
        m["sum"] -= r["rating"]

    def update_record(self, old_rating, r):
        """r already holds the new values; old_rating is the rating before the update: O(1)."""
        self.counts[old_rating] -= 1
        self.counts[r["rating"]] += 1
        m = self.movies[r["movie_id"]]
        m["sum"] += r["rating"] - old_rating
        m["title"] = r["title"]

    def rating_stats(self):
        counts = dict(self.counts)
        total = sum(counts.values())
        s = sum(star * n for star, n in counts.items())

        lowest = 1 # Lowest star that has at least 1 rating
        while lowest < 5 and counts[lowest] == 0:
            lowest += 1

        highest = 5 # Highest star that has at least one rating
        while highest > 1 and counts[highest] == 0:
            highest -= 1

        # finding median by going through all stars until passing the middle
        seen = 0
        median = 1
        for star in range(1, 6):
            seen += counts[star]
            if seen > total // 2:
                median = star
                break

        return {"min": lowest, "max": highest, "average": round(s / total, 2) if total else 0,
                "median": median, "counts": counts}

    def movie_stats(self):
        # for each movie: title, number of ratings, average rating (O(M), not O(R))
        result = []
        for m in self.movies.values():
            if m["count"] > 0:
                result.append({"title": m["title"], "count": m["count"], "sum": m["sum"],
                               "avg": round(m["sum"] / m["count"], 2)})
        return result

    def _top_ten(self, items, field):
        items = items.copy()
        answer = []
        for i in range(10):
            if len(items) == 0:
                break
            best = items[0]
            for item in items:
                if item[field] > best[field]:
                    best = item
            answer.append(best)
            items.remove(best)
        return answer

    def top_ten_by_count(self):
        movies = self.movie_stats()
        return self._top_ten(movies, "count")

    def top_ten_by_avg(self):
        at_least_hundred_ratings = [] # As movies for example with 1 or 2 ratings of 5 stars would beat well-known films with many ratings
        for m in self.movie_stats():
            if m["count"] >= 100:
                at_least_hundred_ratings.append(m)
        return self._top_ten(at_least_hundred_ratings, "avg")


    def plot_rating_pie(self):
        # pie chart: share of each star rating
        counts = self.rating_stats()["counts"]
        labels = ["1 star", "2 stars", "3 stars", "4 stars", "5 stars"]
        values = [counts[1], counts[2], counts[3], counts[4], counts[5]]
        colors = ["red", "orange", "gold", "yellowgreen", "green"]

        fig = plt.figure(figsize=(5, 5))
        plt.pie(values, labels=labels, colors=colors, autopct="%1.1f%%", startangle=90)
        plt.axis("equal")
        plt.title("Rating distribution")
        return fig

    def plot_histogram(self):
        # histogram of movie average ratings
        averages = []
        for m in self.movie_stats():
            averages.append(m["avg"])

        plt.hist(averages, bins=20, color="skyblue", edgecolor="black")
        plt.title("Movie average ratings")
        plt.xlabel("Average rating")
        plt.ylabel("Number of movies")
        plt.show()

    def plot_scatter(self):
        # scatter plot - popularity and average rating
        x = []
        y = []
        for m in self.movie_stats():
            if m["count"] >= 10:
                x.append(m["count"])
                y.append(m["avg"])

        plt.scatter(x, y, s=8, color="purple")
        plt.title("Popularity vs average rating")
        plt.xlabel("Number of ratings")
        plt.ylabel("Average rating")
        plt.show()

    def plot_top_movies(self):
        # bar chart - top 10 most rated movies
        top = self.top_ten_by_count()
        top.reverse()
        names = [m["title"] for m in top]
        values = [m["count"] for m in top]

        plt.barh(names, values, color="teal")
        plt.title("Top 10 most rated movies")
        plt.xlabel("Number of ratings")
        plt.show()

    def plot_all(self):
        self.plot_rating_pie()
        self.plot_histogram()
        self.plot_scatter()
        self.plot_top_movies()
