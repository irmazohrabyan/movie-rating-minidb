import streamlit as st
from storage import Storage
from query_engine import QueryEngine
from analytics import Analytics
from graph import MovieGraph

st.set_page_config(page_title="Movie Rating Mini-DB", layout="wide")


def format_title(title: str) -> str:
    """Move trailing articles (', The', ', A', ', An') to the front of a movie title."""
    if not isinstance(title, str):
        return title
    for article in (", The", ", A", ", An"):
        if title.endswith(article):
            art_word = article[2:]
            base = title[: -len(article)]
            return f"{art_word} {base}"
    return title


@st.cache_resource
def init_system(version="v5"):
    db = Storage("dataset.csv.gz")
    db.load_data()
    qe = QueryEngine(db)
    analytics = Analytics(db, qe)
    graph = MovieGraph(db)
    return db, qe, analytics, graph


db, qe, analytics, graph = init_system()

if "crud_feedback" not in st.session_state:
    st.session_state["crud_feedback"] = None

if "last_rid" not in st.session_state:
    st.session_state["last_rid"] = 1


def clear_crud_feedback():
    st.session_state["crud_feedback"] = None


st.title("Movie Rating Mini-Database System")
st.caption(f"Total loaded rating records: {len(db)}")

tab_search, tab_crud, tab_analytics, tab_graph = st.tabs([
    "Search & Filter",
    "CRUD Operations",
    "Analytics & Charts",
    "Related Movies (BFS Graph)"
])

# --- TAB 1: SEARCH & FILTER ---
with tab_search:
    st.subheader("Search & Range Queries")
    search_mode = st.radio(
        "Select Query Type:",
        [
            "Search by Title",
            "Filter by Genre",
            "Filter by Year Range (AVL Tree)",
            "Filter by Rating Range (AVL Tree)"
        ],
        horizontal=True
    )

    col1, col2 = st.columns([2, 1])
    with col2:
        sort_by = st.selectbox("Sort Results By:", ["rating", "release_year", "title"])
        ascending = st.checkbox("Ascending Order", value=False)

    results = []
    with col1:
        if search_mode == "Search by Title":
            kw = st.text_input("Enter movie title keyword:", value="Star Wars")
            if kw:
                fn = getattr(qe, "search_title", None) or getattr(qe, "search_by_title")
                results = fn(kw, sort_by=sort_by, ascending=ascending)
        elif search_mode == "Filter by Genre":
            genre_kw = st.text_input("Enter genre (e.g., Action, Comedy, Drama):", value="Action")
            if genre_kw:
                fn = getattr(qe, "filter_by_genre", None) or getattr(qe, "search_by_genre")
                results = fn(genre_kw, sort_by=sort_by, ascending=ascending)
        elif search_mode == "Filter by Year Range (AVL Tree)":
            c1, c2 = st.columns(2)
            start_y = c1.number_input("Start Year:", min_value=1900, max_value=2030, value=1995)
            end_y = c2.number_input("End Year:", min_value=1900, max_value=2030, value=2000)
            fn = getattr(qe, "filter_by_year", None) or getattr(qe, "range_by_year")
            results = fn(int(start_y), int(end_y), sort_by=sort_by, ascending=ascending)
        elif search_mode == "Filter by Rating Range (AVL Tree)":
            c1, c2 = st.columns(2)
            min_r = c1.number_input("Min Rating (1-5):", min_value=1, max_value=5, value=4)
            max_r = c2.number_input("Max Rating (1-5):", min_value=1, max_value=5, value=5)
            fn = getattr(qe, "filter_by_rating", None) or getattr(qe, "range_by_rating")
            results = fn(int(min_r), int(max_r), sort_by=sort_by, ascending=ascending)
            
    st.write(f"**Found {len(results)} matching records** (showing top 100):")
    if results:
        formatted_results = [
            {**rec, "title": format_title(rec["title"])}
            for rec in results[:100]
        ]
        st.dataframe(formatted_results, use_container_width=True)

# --- TAB 2: CRUD OPERATIONS ---
with tab_crud:
    st.subheader("Database Record Operations (O(1) Hash Map + AVL & Graph Sync)")
    crud_action = st.radio(
        "Operation:",
        ["Get", "Insert", "Update", "Delete"],
        horizontal=True,
        on_change=clear_crud_feedback
    )

    if crud_action == "Get":
        rid = st.number_input(
            "Enter Rating ID:",
            min_value=1,
            value=int(st.session_state["last_rid"]),
            step=1,
            key="get_rid"
        )
        if st.button("Fetch Record"):
            rec = db.get(int(rid))
            if rec:
                st.session_state["last_rid"] = int(rid)
                movie_node = db.movies.get(rec["movie_id"])
                live_related = (
                    movie_node.get("related_movies", [])
                    if movie_node is not None
                    else rec.get("related_movies", [])
                )
                display_rec = {
                    **rec,
                    "title": format_title(rec["title"]),
                    "related_movies": live_related
                }
                st.session_state["crud_feedback"] = ("json", display_rec)
            else:
                st.session_state["crud_feedback"] = (
                    "warning",
                    f"Record with Rating ID {int(rid)} not found."
                )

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
            related_input = st.text_input(
                "Related Movie IDs (optional, comma-separated, e.g., 1, 260, 1196):",
                key="ins_related"
            )
            submitted_insert = st.form_submit_button("Insert Record")

        if submitted_insert:
            if not new_title.strip():
                st.session_state["crud_feedback"] = (
                    "warning",
                    "Please enter a movie title before inserting."
                )
            else:
                try:
                    related_list = [
                        int(x.strip()) for x in related_input.split(",") if x.strip()
                    ]
                except ValueError:
                    st.session_state["crud_feedback"] = (
                        "error",
                        "Related Movie IDs must be comma-separated whole numbers (e.g., 1, 260)."
                    )
                    related_list = None

                if related_list is not None:
                    mid = int(new_mid)
                    missing_ids = [
                        r_id for r_id in related_list
                        if r_id != mid and db.movies.get(r_id) is None
                    ]
                    if missing_ids:
                        st.session_state["crud_feedback"] = (
                            "error",
                            f"Cannot insert: Related Movie ID(s) {missing_ids} do not exist in the database."
                        )
                    else:
                        clean_related = list(dict.fromkeys(r_id for r_id in related_list if r_id != mid))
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
                            qe.__init__(db)
                            graph.__init__(db)
                            analytics.__init__(db, qe)
                            st.session_state["crud_feedback"] = (
                                "success",
                                f"Inserted '{format_title(new_title.strip())}' (Rating ID {int(new_rid)}, Movie ID {mid})."
                            )
                        else:
                            st.session_state["crud_feedback"] = (
                                "error",
                                f"Rating ID {int(new_rid)} already exists."
                            )

    elif crud_action == "Update":
        upd_rid = st.number_input(
            "Rating ID to Update:",
            min_value=1,
            value=int(st.session_state["last_rid"]),
            step=1,
            key="upd_rid"
        )
        existing_rec = db.get(int(upd_rid))
        if existing_rec:
            movie_node = db.movies.get(existing_rec["movie_id"])
            current_rel = (
                movie_node.get("related_movies", [])
                if movie_node is not None
                else existing_rec.get("related_movies", [])
            )
            st.caption(
                f"Current record — Movie ID: {existing_rec['movie_id']} | "
                f"Title: {format_title(existing_rec['title'])} | "
                f"Year: {existing_rec['release_year']} | "
                f"Genre: {existing_rec['genre']} | "
                f"Rating: {existing_rec['rating']}"
            )
            with st.form("update_form", clear_on_submit=False):
                upd_title = st.text_input("New Title:", value=existing_rec["title"], key=f"upd_title_{int(upd_rid)}")
                c1, c2, c3 = st.columns(3)
                upd_year = c1.number_input(
                    "New Release Year:",
                    value=int(existing_rec["release_year"]),
                    step=1,
                    key=f"upd_year_{int(upd_rid)}"
                )
                upd_genre = c2.text_input(
                    "New Genre:",
                    value=existing_rec["genre"],
                    key=f"upd_genre_{int(upd_rid)}"
                )
                upd_rating = c3.number_input(
                    "New Rating (1-5):",
                    min_value=1,
                    max_value=5,
                    value=int(existing_rec["rating"]),
                    step=1,
                    key=f"upd_rating_{int(upd_rid)}"
                )
                upd_related = st.text_input(
                    "Related Movie IDs (comma-separated):",
                    value=", ".join(str(x) for x in current_rel),
                    key=f"upd_rel_{int(upd_rid)}"
                )
                submitted_update = st.form_submit_button("Update Record")

            if submitted_update:
                try:
                    rel_list = [int(x.strip()) for x in upd_related.split(",") if x.strip()]
                except ValueError:
                    st.session_state["crud_feedback"] = (
                        "error",
                        "Related Movie IDs must be comma-separated whole numbers."
                    )
                    rel_list = None

                if rel_list is not None:
                    mid = existing_rec["movie_id"]
                    missing_ids = [
                        r_id for r_id in rel_list
                        if r_id != mid and db.movies.get(r_id) is None
                    ]
                    if missing_ids:
                        st.session_state["crud_feedback"] = (
                            "error",
                            f"Cannot update: Related Movie ID(s) {missing_ids} do not exist in the database."
                        )
                    else:
                        # Remove old AVL index entries
                        db.year_index.get(existing_rec["release_year"]).remove(int(upd_rid))
                        db.rating_index.get(existing_rec["rating"]).remove(int(upd_rid))

                        # Apply updated fields
                        existing_rec["release_year"] = int(upd_year)
                        existing_rec["rating"] = int(upd_rating)
                        if upd_title.strip():
                            existing_rec["title"] = upd_title.strip()
                        existing_rec["genre"] = upd_genre.strip()

                        clean_rel = list(dict.fromkeys(r_id for r_id in rel_list if r_id != mid))
                        old_rel = (
                            list(movie_node.get("related_movies", []))
                            if movie_node is not None
                            else list(existing_rec.get("related_movies", []))
                        )

                        # Clean up removed bidirectional links
                        for r_id in old_rel:
                            if r_id not in clean_rel:
                                nbr = db.movies.get(r_id)
                                if nbr is not None and mid in nbr.get("related_movies", []):
                                    nbr["related_movies"].remove(mid)

                        existing_rec["related_movies"] = clean_rel
                        if movie_node is not None:
                            movie_node["related_movies"] = list(clean_rel)
                            movie_node["release_year"] = existing_rec["release_year"]
                            movie_node["title"] = existing_rec["title"]
                            movie_node["genre"] = existing_rec["genre"]

                        # Re-index into Hash Map, AVL Trees, and Graph adjacency lists
                        db._add_to_indexes(existing_rec)

                        st.session_state["last_rid"] = int(upd_rid)
                        qe.__init__(db)
                        graph.__init__(db)
                        analytics.__init__(db, qe)
                        st.session_state["crud_feedback"] = (
                            "success",
                            f"Record {int(upd_rid)} updated successfully."
                        )
        else:
            st.warning(f"Record with Rating ID {int(upd_rid)} does not exist.")

    elif crud_action == "Delete":
        del_rid = st.number_input(
            "Rating ID to Delete:",
            min_value=1,
            value=int(st.session_state["last_rid"]),
            step=1,
            key="del_rid"
        )
        if st.button("Delete Record"):
            if db.delete(int(del_rid)):
                qe.__init__(db)
                graph.__init__(db)
                analytics.__init__(db, qe)
                st.session_state["crud_feedback"] = (
                    "success",
                    f"Deleted Rating ID {int(del_rid)}."
                )
            else:
                st.session_state["crud_feedback"] = (
                    "error",
                    f"Record with Rating ID {int(del_rid)} not found."
                )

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

# --- TAB 3: ANALYTICS & CHARTS ---
with tab_analytics:
    st.subheader("Summary Statistics & Visual Analytics")
    stats = analytics.rating_stats()
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Average Rating", f"{stats['average']:.2f}")
    m2.metric("Median Rating", f"{stats['median']:.2f}")
    m3.metric("Min Rating", stats["min"])
    m4.metric("Max Rating", stats["max"])

    col_left, col_right = st.columns(2)
    with col_left:
        st.write("**Top 10 Most Rated Movies**")
        top_count = [
            {**row, "title": format_title(row["title"])} if isinstance(row, dict) and "title" in row else row
            for row in analytics.top_ten_by_count()
        ]
        st.dataframe(top_count, use_container_width=True)
    with col_right:
        st.write("**Top 10 Highest Rated Movies (100+ ratings)**")
        top_avg = [
            {**row, "title": format_title(row["title"])} if isinstance(row, dict) and "title" in row else row
            for row in analytics.top_ten_by_avg()
        ]
        st.dataframe(top_avg, use_container_width=True)

    st.divider()
    c1, c2 = st.columns(2)
    with c1:
        st.pyplot(analytics.plot_rating_pie())
        st.pyplot(analytics.plot_scatter())
    with c2:
        st.pyplot(analytics.plot_histogram())
        st.pyplot(analytics.plot_top_movies())

# --- TAB 4: RELATED MOVIES GRAPH (BFS) ---
with tab_graph:
    st.subheader("Movie Similarity Graph (CLRS BFS)")
    graph_mode = st.radio(
        "Graph Operation:",
        ["Explore Reachable Movies (Within N Hops)", "Find Shortest Path Between Two Movies"],
        horizontal=True
    )

    if graph_mode == "Explore Reachable Movies (Within N Hops)":
        c1, c2 = st.columns(2)
        start_id = c1.number_input("Start Movie ID:", min_value=1, value=1193, step=1)
        max_hops = c2.number_input("Max Hops:", min_value=1, max_value=5, value=2, step=1)
        if st.button("Run BFS Traversal"):
            start_movie = db.movies.get(int(start_id))
            if not start_movie:
                st.error(f"Movie ID {int(start_id)} not found in database.")
            else:
                st.info(f"Starting from: **[{start_id}] {format_title(start_movie['title'])}**")
                reachable = sorted(graph.reachable_within_hops(int(start_id), int(max_hops)))
                if reachable:
                    df_reach = [
                        {"Hops": dist, "Movie ID": mid, "Title": format_title(title)}
                        for dist, mid, title in reachable
                    ]
                    st.dataframe(df_reach, use_container_width=True)
                else:
                    st.warning("No reachable related movies found within the given hop count.")

    elif graph_mode == "Find Shortest Path Between Two Movies":
        c1, c2 = st.columns(2)
        src_id = c1.number_input("Source Movie ID:", min_value=1, value=1193, step=1)
        dst_id = c2.number_input("Target Movie ID:", min_value=1, value=260, step=1)
        if st.button("Find Shortest Path"):
            path = graph.shortest_path(int(src_id), int(dst_id))
            if path:
                formatted_path = []
                for step in path:
                    if ": " in step:
                        mid_part, title_part = step.split(": ", 1)
                        formatted_path.append(f"{mid_part}: {format_title(title_part)}")
                    else:
                        formatted_path.append(step)
                st.success(f"Shortest Path ({len(formatted_path) - 1} hops):")
                st.write(" ➡️ ".join(formatted_path))
            else:
                st.warning(f"No path exists between Movie ID {int(src_id)} and Movie ID {int(dst_id)}.")
