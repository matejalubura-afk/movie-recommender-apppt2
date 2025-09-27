import requests
import pandas as pd

API_KEY = "eb8cc8c298e9989f93240b41715a65dd"  # replace with your TMDB key
BASE_URL = "https://api.themoviedb.org/3"

# -------------------------------
# Get movie details
# -------------------------------
def get_movie_details(movie_id):
    url = f"{BASE_URL}/movie/{movie_id}"
    params = {"api_key": API_KEY, "append_to_response": "credits"}
    try:
        r = requests.get(url, params=params)
        data = r.json()
        return {
            "title": data.get("title"),
            "cast": [c["name"] for c in data.get("credits", {}).get("cast", [])[:5]],
            "tmdb_rating": data.get("vote_average"),
        }
    except Exception as e:
        print(f"Error fetching movie {movie_id}: {e}")
        return None

# -------------------------------
# Get 1 review per movie
# -------------------------------
def get_movie_review(movie_id):
    url = f"{BASE_URL}/movie/{movie_id}/reviews"
    params = {"api_key": API_KEY}
    try:
        r = requests.get(url, params=params)
        reviews = r.json().get("results", [])
        return reviews[0]["content"] if reviews else None
    except:
        return None

# -------------------------------
# Small-scale scraper function
# -------------------------------
def get_small_movie_dataset(start_year, end_year, movies_per_year=5):
    all_movies = []

    for year in range(start_year, end_year + 1):
        print(f"\nProcessing year {year}...")
        # Discover endpoint
        url = f"{BASE_URL}/discover/movie"
        params = {
            "api_key": API_KEY,
            "primary_release_year": year,
            "sort_by": "popularity.desc",
            "page": 1
        }
        r = requests.get(url, params=params)
        results = r.json().get("results", [])[:movies_per_year]

        if not results:
            print(f"No movies found for {year}")
            continue

        for movie in results:
            movie_id = movie["id"]
            details = get_movie_details(movie_id)
            if details:
                details["review"] = get_movie_review(movie_id)
                details["year"] = year
                all_movies.append(details)
                print(f"Fetched: {details['title']}")

    df = pd.DataFrame(all_movies)
    return df

# -------------------------------
# Example usage
# -------------------------------
df_test = get_small_movie_dataset(2023, 2024, movies_per_year=5)
print("\nTest dataset:")
print(df_test)
