import matplotlib.pyplot as plt


class Analytics:
    def __init__(self, storage, query_engine):
        self.storage = storage
        self.qe = query_engine

    def rating_stats(self):
        counts = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        total = 0
        s = 0

        for r in self.storage.get_all_records():
            counts[r["rating"]] += 1
            total += 1
            s += r["rating"]

        lowest = 1 # Lowest star that has at least 1 rating
        while counts[lowest] == 0:
            lowest += 1

        highest = 5 # Highest star that has at least one rating
        while counts[highest] == 0:
            highest -= 1

        # finding median by going through all stars until passing the middle
        seen = 0
        median = 1
        for star in range(1, 6):
            seen += counts[star]
            if seen > total // 2:
                median = star
                break

        return {"min": lowest, "max": highest, "average": round(s / total, 2),
                "median": median, "counts": counts}


    def movie_stats(self):
        # for each movie: title, number of ratings, average rating
        movies = {}
        for r in self.storage.get_all_records():
            m = r["movie_id"]
            if m not in movies:
                movies[m] = {"title": r["title"], "count": 0, "sum": 0}
            movies[m]["count"] += 1
            movies[m]["sum"] += r["rating"]

        result = [] # Calculating the average of each movie
        for m in movies:
            movies[m]["avg"] = round(movies[m]["sum"] / movies[m]["count"], 2)
            result.append(movies[m])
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
        counts = self.rating_stats()["counts"]
        labels = ["1 star", "2 stars", "3 stars", "4 stars", "5 stars"]
        values = [counts[1], counts[2], counts[3], counts[4], counts[5]]
        colors = ["red", "orange", "gold", "yellowgreen", "green"]

        fig, ax = plt.subplots(figsize=(5, 5))
        ax.pie(values, labels=labels, colors=colors, autopct="%1.1f%%", startangle=90)
        ax.set_aspect("equal")   # forces a perfect circle
        ax.set_title("Rating distribution")
        return fig
        
    def plot_histogram(self):
        # histogram of movie average ratings
        averages = []
        for m in self.movie_stats():
            averages.append(m["avg"])

        fig = plt.figure(figsize=(6, 4))
        plt.hist(averages, bins=20, color="skyblue", edgecolor="black")
        plt.title("Movie average ratings")
        plt.xlabel("Average rating")
        plt.ylabel("Number of movies")
        return fig

    def plot_scatter(self):
        # scatter plot - popularity and average rating
        x = []
        y = []
        for m in self.movie_stats():
            if m["count"] >= 10:
                x.append(m["count"])
                y.append(m["avg"])

        fig = plt.figure(figsize=(6, 4))
        plt.scatter(x, y, s=8, color="purple")
        plt.title("Popularity vs average rating")
        plt.xlabel("Number of ratings")
        plt.ylabel("Average rating")
        return fig

    def plot_top_movies(self):
        # bar chart - top 10 most rated movies
        top = self.top_ten_by_count()
        top.reverse()
        names = [m["title"] for m in top]
        values = [m["count"] for m in top]

        fig = plt.figure(figsize=(8, 4))
        plt.barh(names, values, color="teal")
        plt.title("Top 10 most rated movies")
        plt.xlabel("Number of ratings")
        plt.tight_layout()
        return fig

    def plot_all(self):
        return [self.plot_rating_pie(), self.plot_histogram(),
                self.plot_scatter(), self.plot_top_movies()]
