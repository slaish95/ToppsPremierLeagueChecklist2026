from pathlib import Path

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="Topps Premier League Checklist Tracker",
    page_icon="⚽",
    layout="wide",
)

CSV_FILENAME = "topps_premier_league_2025_26_checklist.csv"


@st.cache_data
def load_checklist(csv_path: str):
    df = pd.read_csv(csv_path).fillna("")
    df = df.reset_index(drop=True)
    df["row_id"] = df.index.astype(str)
    return df


def initialize_state(df):
    if "owned_counts" not in st.session_state:
        st.session_state.owned_counts = {
            str(row_id): 0 for row_id in df["row_id"].tolist()
        }

    if "search" not in st.session_state:
        st.session_state.search = ""

    if "view_mode" not in st.session_state:
        st.session_state.view_mode = "All Cards"

    if "loaded_filename" not in st.session_state:
        st.session_state.loaded_filename = "None loaded"


def increment(row_id):
    st.session_state.owned_counts[row_id] += 1


def decrement(row_id):
    current = st.session_state.owned_counts[row_id]
    st.session_state.owned_counts[row_id] = max(0, current - 1)


def reset_counts():
    for row_id in st.session_state.owned_counts:
        st.session_state.owned_counts[row_id] = 0
    st.session_state.loaded_filename = "None loaded"


def load_uploaded_collection(uploaded_file, df):
    try:
        uploaded_df = pd.read_csv(uploaded_file)

        if "row_id" not in uploaded_df.columns or "ownedCount" not in uploaded_df.columns:
            st.sidebar.error("Uploaded file must contain row_id and ownedCount columns.")
            return

        loaded_counts = {
            str(row_id): 0 for row_id in df["row_id"].tolist()
        }

        for _, row in uploaded_df.iterrows():
            row_id = str(row["row_id"])
            owned_count = int(row["ownedCount"])

            if row_id in loaded_counts:
                loaded_counts[row_id] = max(0, owned_count)

        st.session_state.owned_counts = loaded_counts
        st.session_state.loaded_filename = uploaded_file.name
        st.sidebar.success("Collection loaded successfully.")
        st.rerun()

    except Exception as e:
        st.sidebar.error(f"Could not load file: {e}")


def apply_filters(df, selected_subsets, selected_teams):
    filtered = df.copy()
    filtered["ownedCount"] = filtered["row_id"].map(
        lambda x: st.session_state.owned_counts.get(str(x), 0)
    )

    search = st.session_state.search.strip().lower()
    if search:
        mask = (
            filtered["card_code"].astype(str).str.lower().str.contains(search, na=False)
            | filtered["subset"].astype(str).str.lower().str.contains(search, na=False)
            | filtered["team"].astype(str).str.lower().str.contains(search, na=False)
            | filtered["player_1"].astype(str).str.lower().str.contains(search, na=False)
            | filtered["player_2"].astype(str).str.lower().str.contains(search, na=False)
        )
        filtered = filtered[mask]

    if selected_subsets:
        filtered = filtered[filtered["subset"].isin(selected_subsets)]

    if selected_teams:
        filtered = filtered[filtered["team"].isin(selected_teams)]

    if st.session_state.view_mode == "Missing Cards":
        filtered = filtered[filtered["ownedCount"] == 0]
    elif st.session_state.view_mode == "Owned Cards":
        filtered = filtered[filtered["ownedCount"] > 0]
    elif st.session_state.view_mode == "Duplicates":
        filtered = filtered[filtered["ownedCount"] > 1]

    return filtered.reset_index(drop=True)


def export_collection_csv() -> str:
    export_df = pd.DataFrame([
        {"row_id": row_id, "ownedCount": count}
        for row_id, count in st.session_state.owned_counts.items()
    ])
    return export_df.to_csv(index=False)


def main():
    csv_path = Path(__file__).with_name(CSV_FILENAME)

    if not csv_path.exists():
        st.error("Checklist CSV file not found.")
        st.stop()

    df = load_checklist(str(csv_path))
    initialize_state(df)

    st.image("banner.png", width="stretch")

    st.markdown("""
    <p style='text-align: center; color: gray; font-size:16px;'>
    Track your collection • Find missing cards • Spot duplicates
    </p>
    """, unsafe_allow_html=True)

    st.markdown("""
    <p style='text-align: center; color: gray; font-size:14px;'>
    <b>Fan-made tool:</b> This project is a personal collection tracker and is not affiliated with or endorsed by Topps or the Premier League.
    </p>
    """, unsafe_allow_html=True)

    st.divider()

    st.sidebar.image("logo.png", width=150)
    st.sidebar.header("Collection")

    uploaded_file = st.sidebar.file_uploader(
        "Load Collection File",
        type=["csv"]
    )
    if uploaded_file is not None:
        if uploaded_file.name != st.session_state.loaded_filename:
            load_uploaded_collection(uploaded_file, df)

    st.sidebar.caption(f"Loaded file: {st.session_state.loaded_filename}")

    export_name = st.sidebar.text_input(
        "Save file name",
        value="my_collection"
    )

    st.sidebar.download_button(
        label="⬇ Download My Collection",
        data=export_collection_csv(),
        file_name=f"{export_name}.csv",
        mime="text/csv"
    )

    if st.sidebar.button("Reset All Counts"):
        reset_counts()
        st.sidebar.success("All counts reset.")
        st.rerun()

    st.sidebar.divider()
    st.sidebar.header("Filters")

    st.sidebar.text_input(
        "Search",
        key="search",
        placeholder="Search by code, player, team, or subset",
    )

    st.sidebar.radio(
        "View",
        ["All Cards", "Missing Cards", "Owned Cards", "Duplicates"],
        key="view_mode",
    )

    subset_options = sorted(df["subset"].dropna().unique().tolist())
    selected_subsets = st.sidebar.multiselect(
        "Select subset(s)",
        options=subset_options,
        default=[]
    )

    team_options = sorted(df["team"].dropna().unique().tolist())
    selected_teams = st.sidebar.multiselect(
        "Select team(s)",
        options=team_options,
        default=[]
    )

    st.sidebar.caption("Leave team/subset blank to show all.")

    df["ownedCount"] = df["row_id"].map(
        lambda x: st.session_state.owned_counts.get(str(x), 0)
    )

    total = len(df)
    owned = int((df["ownedCount"] > 0).sum())
    missing = int((df["ownedCount"] == 0).sum())
    duplicates = int((df["ownedCount"] > 1).sum())

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("📦 Total Cards", total)
    c2.metric("✅ Owned", owned)
    c3.metric("❌ Missing", missing)
    c4.metric("📚 Duplicates", duplicates)

    st.divider()

    filtered = apply_filters(df, selected_subsets, selected_teams)

    ITEMS_PER_PAGE = 20
    total_pages = max(1, (len(filtered) - 1) // ITEMS_PER_PAGE + 1)
    
    if "page_number" not in st.session_state:
        st.session_state.page_number = 1
        
    # Ensure page number is within valid range after filtering
    if st.session_state.page_number > total_pages:
        st.session_state.page_number = total_pages
    if st.session_state.page_number < 1:
        st.session_state.page_number = 1

    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col1:
        if st.button("⬅️ Previous", disabled=(st.session_state.page_number <= 1), use_container_width=True):
            st.session_state.page_number -= 1
            st.rerun()
            
    with col2:
        st.markdown(f"<p style='text-align: center; font-weight: bold;'>Page {st.session_state.page_number} of {total_pages}<br/><span style='font-size: 0.8em; font-weight: normal; color: gray;'>Showing {len(filtered)} cards total</span></p>", unsafe_allow_html=True)
        
    with col3:
        if st.button("Next ➡️", disabled=(st.session_state.page_number >= total_pages), use_container_width=True):
            st.session_state.page_number += 1
            st.rerun()

    st.divider()

    header = st.columns([1.2, 2.8, 2.2, 2.6, 0.8, 1.0, 0.8])
    header[0].write("**Code**")
    header[1].write("**Subset**")
    header[2].write("**Team**")
    header[3].write("**Player(s)**")
    header[5].write("**Owned**")

    start_idx = (st.session_state.page_number - 1) * ITEMS_PER_PAGE
    end_idx = start_idx + ITEMS_PER_PAGE
    paginated_filtered = filtered.iloc[start_idx:end_idx]

    for _, row in paginated_filtered.iterrows():
        row_id = str(row["row_id"])

        player_text = str(row["player_1"])
        if str(row["player_2"]).strip():
            player_text += f" / {row['player_2']}"

        cols = st.columns([1.2, 2.8, 2.2, 2.6, 0.8, 1.0, 0.8])

        cols[0].write(str(row["card_code"]))
        cols[1].write(str(row["subset"]))
        cols[2].write(str(row["team"]))
        cols[3].write(player_text)
        

        if cols[4].button("-", key=f"minus_{row_id}"):
            decrement(row_id)
            st.rerun()
        
        cols[5].write(st.session_state.owned_counts.get(row_id, 0))
        
        if cols[6].button("+", key=f"plus_{row_id}"):
            increment(row_id)
            st.rerun()
        
    


if __name__ == "__main__":
    main()