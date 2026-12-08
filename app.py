import streamlit as st
import matplotlib.pyplot as plt
from storage import Storage
from query_engine import QueryEngine
from analytics import Analytics
from graph import MovieGraph

st.set_page_config(page_title="Movie Rating Mini-DB", layout="wide")

MAX_SORT = 400000   # sorting more results than this would be too slow


def format_title(title):
    """Move trailing articles (', The', ', A', ', An') to the front of a title."""
    if not isinstance(title, str):
        return title
    for article in (", The", ", A", ", An"):
        if title.endswith(article):
            return article[2:] + " " + title[: -len(article)]
    return title


def format_rows(rows):
    """Copy of the rows with nicer titles (works for rows that have a 'title')."""
    out = []
    for row in rows:
        if isinstance(row, dict) and "title" in row:
            row = {**row, "title": format_title(row["title"])}
        out.append(row)
    return out

def sort_key(field):
    """Sort titles the way they are displayed ('The Matrix', not 'Matrix, The')."""
    if field == "title":
        return lambda r: format_title(r["title"]).lower()
    return lambda r: r[field]

@st.cache_resource
def init_system(version="v7"):
    db = Storage("dataset.csv.gz")
    db.load_data()
    qe = QueryEngine(db)
    analytics = Analytics(db, qe)
    graph = MovieGraph(db)
    return db, qe, analytics, graph


db, qe, analytics, graph = init_system()


# ---------- session state ----------
if "crud_feedback" not in st.session_state:
    st.session_state["crud_feedback"] = None
if "last_rid" not in st.session_state:
    st.session_state["last_rid"] = 1
if "data_version" not in st.session_state:
    st.session_state["data_version"] = 0


def clear_crud_feedback():
    st.session_state["crud_feedback"] = None


def set_feedback(kind, payload):
    st.session_state["crud_feedback"] = (kind, payload)


def refresh():
    """Rebuild the helper structures after the data changed."""
    qe.__init__(db)
    graph.__init__(db)
    analytics.__init__(db, qe)
    st.session_state["data_version"] += 1   # makes the cached charts/tables refresh


def choose_count(total, label):
    """Number box: how many results to show. Default 50, maximum = number found."""
    if total == 0:
        return 0
    return int(st.number_input(label, min_value=1, max_value=total,
                               value=min(50, total), step=1))


def parse_ids(text):
    """'1, 260, 1196' -> [1, 260, 1196]; returns None if the text is invalid."""
    try:
        return [int(x.strip()) for x in text.split(",") if x.strip()]
    except ValueError:
        return None


def missing_movie_ids(ids, own_id):
    return [i for i in ids if i != own_id and db.movies.get(i) is None]


# ---------- cached analytics (only recomputed when the data changes) ----------
@st.cache_data
def get_tables(version):
    return (analytics.rating_stats(),
            analytics.top_ten_by_count(),
            analytics.top_ten_by_avg())


def make_figure(plot_function):
    """Call a plot method and return its figure (works with or without a return value)."""
    plt.close("all")
    result = plot_function()
    fig = result if result is not None else plt.gcf()
    return fig


@st.cache_resource
def get_figures(version):
    figs = [make_figure(analytics.plot_rating_pie),
            make_figure(analytics.plot_scatter),
            make_figure(analytics.plot_histogram),
            make_figure(analytics.plot_top_movies)]
    plt.close("all")
    return figs


# ---------- page ----------
st.title("Movie Rating Mini-Database System")
st.caption("Total loaded rating records: " + str(len(db)))

tab_search, tab_crud, tab_analytics, tab_graph = st.tabs([
    "Search & Filter",
    "CRUD Operations",
    "Analytics & Charts",
    "Related Movies (Graph)"
])

# =============== TAB 1: SEARCH & FILTER ===============
with tab_search:
    st.subheader("Search & Range Queries")
    search_mode = st.radio(
        "Select Query Type:",
        ["Search by Title",
         "Filter by Genre",
         "Filter by Year Range (AVL Tree)",
         "Filter by Rating Range (AVL Tree)"],
        horizontal=True
    )

    col1, col2 = st.columns([2, 1])
    with col2:
        sort_field = st.selectbox("Sort Results By:", ["rating", "release_year", "title"])
        ascending = st.checkbox("Ascending Order", value=False)

    results = []
    with col1:
        if search_mode == "Search by Title":
            kw = st.text_input("Enter the full movie title (without the year):", value="Toy Story")
            if kw:
                results = qe.search_by_title(kw)
        elif search_mode == "Filter by Genre":
            genre_kw = st.text_input("Enter genre (e.g., Action, Comedy, Drama):", value="Action")
            if genre_kw:
                results = qe.filter_by_genre(genre_kw)
        elif search_mode == "Filter by Year Range (AVL Tree)":
            c1, c2 = st.columns(2)
            start_y = c1.number_input("Start Year:", min_value=1900, max_value=2030, value=1995)
            end_y = c2.number_input("End Year:", min_value=1900, max_value=2030, value=2000)
            results = qe.filter_by_year(int(start_y), int(end_y))
        else:
            c1, c2 = st.columns(2)
            min_r = c1.number_input("Min Rating (1-5):", min_value=1, max_value=5, value=4)
            max_r = c2.number_input("Max Rating (1-5):", min_value=1, max_value=5, value=5)
            results = qe.filter_by_rating(int(min_r), int(max_r))

    # records deleted earlier can still be in the title/genre lists, so skip them
    results = [r for r in results if r is not None]

    if 0 < len(results) <= MAX_SORT:
        results = qe.sort_by(results, key=sort_key(sort_field), reverse=not ascending)   # custom merge sort
    elif len(results) > MAX_SORT:
        results = sorted(results, key=sort_key(sort_field), reverse=not ascending)       # too many for the pure-Python merge sort

    st.write("**Found " + str(len(results)) + " matching records**")
    if results:
        show_n = choose_count(len(results), "How many results to show (max = number found):")
        st.dataframe(format_rows(results[:show_n]), width="stretch")

# =============== TAB 2: CRUD ===============
with tab_crud:
    st.subheader("Database Record Operations")
    crud_action = st.radio(
        "Operation:",
        ["Get", "Insert", "Update", "Delete"],
        horizontal=True,
        on_change=clear_crud_feedback
    )

    # ---------- GET ----------
    if crud_action == "Get":
        rid = st.number_input("Enter Rating ID:", min_value=1,
                              value=int(st.session_state["last_rid"]), step=1, key="get_rid", on_change=clear_crud_feedback)
        if st.button("Fetch Record"):
            rec = db.get(int(rid))
            if rec:
                st.session_state["last_rid"] = int(rid)
                node = db.movies.get(rec["movie_id"])
                related = node.get("related_movies", []) if node is not None else rec.get("related_movies", [])
                set_feedback("json", {**rec, "title": format_title(rec["title"]), "related_movies": related})
            else:
                set_feedback("warning", "Record with Rating ID " + str(int(rid)) + " not found.")

    # ---------- INSERT ----------
    elif crud_action == "Insert":
        with st.form("insert_form", clear_on_submit=False):
            c1, c2 = st.columns(2)
            new_rid = c1.number_input("New Rating ID:", min_value=1, value=1000210, step=1, key="ins_rid")
            new_mid = c2.number_input("Movie ID:", min_value=1, value=90001, step=1, key="ins_mid")
            new_title = st.text_input("Title:", key="ins_title")
            c3, c4, c5 = st.columns(3)
            new_year = c3.number_input("Release Year:", value=2000, step=1, key="ins_year")
            new_genre = c4.text_input("Genre (e.g., Drama|Romance):", key="ins_genre")
            new_rating = c5.number_input("Rating (1-5):", min_value=1, max_value=5, value=5, key="ins_rating")
            related_input = st.text_input("Related Movie IDs (optional, comma-separated):", key="ins_related")
            submitted_insert = st.form_submit_button("Insert Record")

        if submitted_insert:
            mid = int(new_mid)
            related_list = parse_ids(related_input)
            if not new_title.strip():
                set_feedback("warning", "Please enter a movie title before inserting.")
            elif related_list is None:
                set_feedback("error", "Related Movie IDs must be comma-separated whole numbers.")
            elif missing_movie_ids(related_list, mid):
                set_feedback("error", "Cannot insert: Related Movie ID(s) "
                             + str(missing_movie_ids(related_list, mid)) + " do not exist in the database.")
            else:
                clean_related = list(dict.fromkeys(i for i in related_list if i != mid))
                record = {
                    "rating_id": int(new_rid),
                    "movie_id": mid,
                    "title": new_title.strip(),
                    "release_year": int(new_year),
                    "genre": new_genre.strip(),
                    "rating": int(new_rating),
                    "related_movies": clean_related
                }
                if db.insert(record):
                    st.session_state["last_rid"] = int(new_rid)
                    refresh()
                    set_feedback("success", "Inserted '" + format_title(new_title.strip())
                                 + "' (Rating ID " + str(int(new_rid)) + ", Movie ID " + str(mid)
                                 + ", year " + str(int(new_year)) + ", rating " + str(int(new_rating))
                                 + ", related movies " + str(clean_related) + ").")
                else:
                    set_feedback("error", "Cannot insert: Rating ID " + str(int(new_rid)) + " already exists.")

    # ---------- UPDATE ----------
    elif crud_action == "Update":
        upd_rid = int(st.number_input("Rating ID to Update:", min_value=1,
                                      value=int(st.session_state["last_rid"]), step=1, key="upd_rid", on_change=clear_crud_feedback))
        existing = db.get(upd_rid)

        if not existing:
            st.warning("Record with Rating ID " + str(upd_rid) + " does not exist.")
        else:
            mid = existing["movie_id"]
            node = db.movies.get(mid)
            current_rel = node.get("related_movies", []) if node is not None else existing.get("related_movies", [])

            st.caption("Current record - Movie ID: " + str(mid)
                       + " | Title: " + format_title(existing["title"])
                       + " | Year: " + str(existing["release_year"])
                       + " | Genre: " + existing["genre"]
                       + " | Rating: " + str(existing["rating"]))

            with st.form("update_form", clear_on_submit=False):
                upd_title = st.text_input("New Title:", value=existing["title"], key="upd_title_" + str(upd_rid))
                c1, c2, c3 = st.columns(3)
                upd_year = c1.number_input("New Release Year:", value=int(existing["release_year"]),
                                           step=1, key="upd_year_" + str(upd_rid))
                upd_genre = c2.text_input("New Genre:", value=existing["genre"], key="upd_genre_" + str(upd_rid))
                upd_rating = c3.number_input("New Rating (1-5):", min_value=1, max_value=5,
                                             value=int(existing["rating"]), step=1, key="upd_rating_" + str(upd_rid))
                upd_related = st.text_input("Related Movie IDs (comma-separated):",
                                            value=", ".join(str(x) for x in current_rel),
                                            key="upd_rel_" + str(upd_rid))
                submitted_update = st.form_submit_button("Update Record")

            if submitted_update:
                rel_list = parse_ids(upd_related)
                if rel_list is None:
                    set_feedback("error", "Related Movie IDs must be comma-separated whole numbers.")
                elif missing_movie_ids(rel_list, mid):
                    set_feedback("error", "Cannot update: Related Movie ID(s) "
                                 + str(missing_movie_ids(rel_list, mid)) + " do not exist.")
                else:
                    clean_rel = list(dict.fromkeys(i for i in rel_list if i != mid))
                    new_title_text = upd_title.strip() if upd_title.strip() else existing["title"]

                    # find out what really changed
                    changes = []
                    if new_title_text != existing["title"]:
                        changes.append("title: " + existing["title"] + " -> " + new_title_text)
                    if int(upd_year) != existing["release_year"]:
                        changes.append("year: " + str(existing["release_year"]) + " -> " + str(int(upd_year)))
                    if upd_genre.strip() != existing["genre"]:
                        changes.append("genre: " + existing["genre"] + " -> " + upd_genre.strip())
                    if int(upd_rating) != existing["rating"]:
                        changes.append("rating: " + str(existing["rating"]) + " -> " + str(int(upd_rating)))
                    added = [i for i in clean_rel if i not in current_rel]
                    removed = [i for i in current_rel if i not in clean_rel]
                    if added:
                        changes.append("related movies added: " + str(added))
                    if removed:
                        changes.append("related movies removed: " + str(removed))

                    if not changes:
                        set_feedback("warning", "Nothing to update: all values are the same as before.")
                    else:
                        # 1. remove the record from the old AVL index lists
                        db.year_index.get(existing["release_year"]).remove(upd_rid)
                        db.rating_index.get(existing["rating"]).remove(upd_rid)

                        # 2. change the fields
                        existing["release_year"] = int(upd_year)
                        existing["rating"] = int(upd_rating)
                        existing["genre"] = upd_genre.strip()
                        existing["title"] = new_title_text

                        # 3. keep the graph links in sync (links go both ways)
                        for r_id in removed:
                            neighbour = db.movies.get(r_id)
                            if neighbour is not None and mid in neighbour.get("related_movies", []):
                                neighbour["related_movies"].remove(mid)
                        for r_id in added:
                            neighbour = db.movies.get(r_id)
                            if neighbour is not None:
                                links = neighbour.setdefault("related_movies", [])
                                if mid not in links:
                                    links.append(mid)

                        existing["related_movies"] = clean_rel
                        if node is not None:
                            node["related_movies"] = list(clean_rel)
                            node["release_year"] = existing["release_year"]
                            node["title"] = existing["title"]
                            node["genre"] = existing["genre"]

                        # 4. put it back into the hash map and the AVL indexes
                        db._add_to_indexes(existing)

                        st.session_state["last_rid"] = upd_rid
                        refresh()
                        set_feedback("success", "Updated Rating ID " + str(upd_rid) + " ("
                                     + format_title(existing["title"]) + "). Changes - "
                                     + "; ".join(changes))

    # ---------- DELETE ----------
    elif crud_action == "Delete":
        del_rid = int(st.number_input("Rating ID to Delete:", min_value=1,
                                      value=int(st.session_state["last_rid"]), step=1, key="del_rid", on_change=clear_crud_feedback))
        if st.button("Delete Record"):
            old_rec = db.get(del_rid)
            if old_rec is not None and db.delete(del_rid):
                refresh()
                set_feedback("success", "Deleted Rating ID " + str(del_rid) + " ("
                             + format_title(old_rec["title"]) + ", " + str(old_rec["release_year"])
                             + ", rating " + str(old_rec["rating"]) + ").")
            else:
                set_feedback("error", "Record with Rating ID " + str(del_rid) + " not found.")

    # ---------- feedback message ----------
    feedback = st.session_state.get("crud_feedback")
    if feedback:
        kind, payload = feedback
        if kind == "success":
            st.success(payload)
        elif kind == "error":
            st.error(payload)
        elif kind == "warning":
            st.warning(payload)
        elif kind == "json":
            st.json(payload)

# =============== TAB 3: ANALYTICS ===============
with tab_analytics:
    st.subheader("Summary Statistics & Visual Analytics")
    version = st.session_state["data_version"]
    stats, top_count, top_avg = get_tables(version)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Average Rating", f"{stats['average']:.2f}")
    m2.metric("Median Rating", stats["median"])
    m3.metric("Min Rating", stats["min"])
    m4.metric("Max Rating", stats["max"])

    col_left, col_right = st.columns(2)
    with col_left:
        st.write("**Top 10 Most Rated Movies**")
        st.dataframe(format_rows(top_count), width="stretch")
    with col_right:
        st.write("**Top 10 Highest Rated Movies (100+ ratings)**")
        st.dataframe(format_rows(top_avg), width="stretch")

    st.divider()
    figs = get_figures(version)
    c1, c2 = st.columns(2)
    with c1:
        st.pyplot(figs[0])
        st.pyplot(figs[1])
    with c2:
        st.pyplot(figs[2])
        st.pyplot(figs[3])

# =============== TAB 4: GRAPH ===============
with tab_graph:
    st.subheader("Movie Similarity Graph")
    graph_mode = st.radio(
        "Graph Operation:",
        ["Explore Reachable Movies (Within N Hops)", "Find Shortest Path Between Two Movies"],
        horizontal=True
    )

    if graph_mode == "Explore Reachable Movies (Within N Hops)":
        c1, c2 = st.columns(2)
        start_id = int(c1.number_input("Start Movie ID:", min_value=1, value=1193, step=1))
        max_hops = int(c2.number_input("Max Hops:", min_value=1, max_value=5, value=2, step=1))
        if st.button("Run BFS Traversal"):
            start_movie = db.movies.get(start_id)
            if not start_movie:
                st.error("Movie ID " + str(start_id) + " not found in database.")
            else:
                st.info("Starting from: **[" + str(start_id) + "] " + format_title(start_movie["title"]) + "**")
                reachable = sorted(graph.reachable_within_hops(start_id, max_hops))
                if reachable:
                    rows = []
                    for dist, mid, title in reachable:
                        rows.append({"Hops": dist, "Movie ID": mid, "Title": format_title(title)})
                    st.write(str(len(rows)) + " movies found")
                    graph_n = choose_count(len(rows), "How many related movies to show (max = number found):")
                    st.dataframe(rows[:graph_n], width="stretch")
                else:
                    st.warning("No reachable related movies found within the given hop count.")

    else:
        c1, c2 = st.columns(2)
        src_id = int(c1.number_input("Source Movie ID:", min_value=1, value=1193, step=1))
        dst_id = int(c2.number_input("Target Movie ID:", min_value=1, value=260, step=1))
        if st.button("Find Shortest Path"):
            path = graph.shortest_path(src_id, dst_id)
            if path:
                nice_path = []
                for step in path:
                    if isinstance(step, str) and ": " in step:
                        mid_part, title_part = step.split(": ", 1)
                        nice_path.append(mid_part + ": " + format_title(title_part))
                    else:
                        nice_path.append(str(step))
                st.success("Shortest Path (" + str(len(nice_path) - 1) + " hops):")
                st.write(" ➡️ ".join(nice_path))
            else:
                st.warning("No path exists between Movie ID " + str(src_id) + " and Movie ID " + str(dst_id) + ".")
