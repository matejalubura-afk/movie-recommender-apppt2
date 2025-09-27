import requests
import pandas as pd
import json
import time
import sqlite3
from datetime import datetime

class PopularMovieScraper:
    def __init__(self, api_key, db_path="popular_movies.db", omdb_api_key=None):
        self.api_key = api_key
        self.omdb_api_key = omdb_api_key  # Optional OMDb API key for IMDb ratings
        self.base_url = "https://api.themoviedb.org/3"
        self.omdb_url = "http://www.omdbapi.com/"
        self.db_path = db_path
        
        # Rate limiting
        self.last_request_time = 0
        self.min_request_interval = 0.25
        
        # OMDb rate limiting (1000 requests/day free)
        self.last_omdb_request = 0
        self.omdb_interval = 0.1
        
        # Minimum thresholds for quality movies
        self.min_vote_count = 100  # At least 100 votes
        self.min_popularity = 5.0   # Minimum popularity score
        self.min_budget = 100000    # At least $100k budget (filters out very low budget)
        
        self.init_database()
    
    def init_database(self):
        """Initialize database with enhanced schema for popular movies"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS movies (
                id INTEGER PRIMARY KEY,
                tmdb_id INTEGER UNIQUE,
                title TEXT NOT NULL,
                original_title TEXT,
                release_date TEXT,
                year INTEGER,
                genres TEXT,
                director TEXT,
                top_cast TEXT,
                plot_summary TEXT,
                tagline TEXT,
                tmdb_rating REAL,
                imdb_rating REAL,
                imdb_votes INTEGER,
                vote_count INTEGER,
                popularity REAL,
                runtime INTEGER,
                budget BIGINT,
                revenue BIGINT,
                profit BIGINT,
                roi_percentage REAL,
                poster_url TEXT,
                backdrop_url TEXT,
                imdb_id TEXT,
                original_language TEXT,
                production_companies TEXT,
                production_countries TEXT,
                spoken_languages TEXT,
                keywords TEXT,
                adult INTEGER DEFAULT 0,
                status TEXT,
                homepage TEXT,
                scraped_at TEXT,
                data_quality_score INTEGER
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY,
                tmdb_review_id TEXT UNIQUE,
                movie_id INTEGER,
                author TEXT,
                author_rating REAL,
                content TEXT,
                content_length INTEGER,
                created_at TEXT,
                language TEXT,
                scraped_at TEXT
            )
        ''')
        
        # Enhanced indexes
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_movies_year ON movies(year)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_movies_popularity ON movies(popularity)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_movies_quality ON movies(data_quality_score)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_movies_budget ON movies(budget)')
        
        conn.commit()
        conn.close()
        print("Database initialized for popular movies")
    
    def make_request(self, url, params=None):
        """Rate-limited API request"""
        current_time = time.time()
        if current_time - self.last_request_time < self.min_request_interval:
            time.sleep(self.min_request_interval - (current_time - self.last_request_time))
        
        if params is None:
            params = {}
        params['api_key'] = self.api_key
        
        try:
            response = requests.get(url, params=params, timeout=15)
            self.last_request_time = time.time()
            
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 429:
                print("Rate limit hit, waiting...")
                time.sleep(1)
                return self.make_request(url, {k: v for k, v in params.items() if k != 'api_key'})
            else:
                print(f"API Error {response.status_code}: {response.text}")
                return None
        except Exception as e:
            print(f"Request failed: {e}")
            return None
    
    def get_imdb_rating(self, imdb_id):
        """Get IMDb rating using OMDb API or fallback method"""
        if not imdb_id:
            return None, None
        
        # Method 1: OMDb API (if key provided)
        if self.omdb_api_key:
            return self.get_omdb_rating(imdb_id)
        
        # Method 2: Use IMDb datasets (fallback - would need implementation)
        # Method 3: Web scraping IMDb (not recommended due to rate limits)
        
        return None, None
    
    def get_omdb_rating(self, imdb_id):
        """Get IMDb rating from OMDb API"""
        if not self.omdb_api_key:
            return None, None
        
        # Rate limit OMDb requests
        current_time = time.time()
        if current_time - self.last_omdb_request < self.omdb_interval:
            time.sleep(self.omdb_interval - (current_time - self.last_omdb_request))
        
        params = {
            'apikey': self.omdb_api_key,
            'i': imdb_id,  # IMDb ID
            'plot': 'short'
        }
        
        try:
            response = requests.get(self.omdb_url, params=params, timeout=10)
            self.last_omdb_request = time.time()
            
            if response.status_code == 200:
                data = response.json()
                if data.get('Response') == 'True':
                    imdb_rating = data.get('imdbRating')
                    imdb_votes = data.get('imdbVotes', '').replace(',', '')
                    
                    try:
                        imdb_rating = float(imdb_rating) if imdb_rating != 'N/A' else None
                        imdb_votes = int(imdb_votes) if imdb_votes and imdb_votes != 'N/A' else None
                        return imdb_rating, imdb_votes
                    except (ValueError, TypeError):
                        return None, None
            
            return None, None
            
        except Exception as e:
            print(f"OMDb request failed: {e}")
            return None, None
    
    def get_top_movies_by_year(self, year, max_movies=100):
        """Get top popular movies for a specific year using discover endpoint"""
        print(f"Getting top {max_movies} movies for {year}...")
        
        all_movies = []
        page = 1
        
        while len(all_movies) < max_movies:
            url = f"{self.base_url}/discover/movie"
            params = {
                'primary_release_year': year,
                'sort_by': 'popularity.desc',
                'vote_count.gte': self.min_vote_count,  # At least 100 votes
                'page': page,
                'include_adult': 'false'
            }
            
            data = self.make_request(url, params)
            if not data or not data.get('results'):
                break
            
            movies = data.get('results', [])
            
            # Filter movies by quality criteria
            for movie in movies:
                if len(all_movies) >= max_movies:
                    break
                
                # Additional quality checks
                if (movie.get('vote_count', 0) >= self.min_vote_count and 
                    movie.get('popularity', 0) >= self.min_popularity and
                    movie.get('vote_average', 0) > 0):
                    all_movies.append(movie)
            
            page += 1
            if page > data.get('total_pages', 1):
                break
        
        print(f"Found {len(all_movies)} quality movies for {year}")
        return all_movies[:max_movies]
    
    def get_movie_details(self, movie_id):
        """Get comprehensive movie details with quality filtering"""
        url = f"{self.base_url}/movie/{movie_id}"
        params = {
            'append_to_response': 'credits,keywords,videos,reviews'
        }
        
        data = self.make_request(url, params)
        if not data:
            return None
        
        try:
            # Quality check - skip if missing essential data
            if not data.get('title') or not data.get('release_date'):
                return None
            
            # Extract credits
            credits = data.get('credits', {})
            
            # Get director
            crew = credits.get('crew', [])
            directors = [person['name'] for person in crew if person.get('job') == 'Director']
            director = ', '.join(directors[:2])  # Top 2 directors
            
            # Get top cast (more selective)
            cast_list = credits.get('cast', [])[:8]  # Top 8 actors
            cast_info = []
            for actor in cast_list:
                if actor.get('name') and actor.get('character'):
                    cast_info.append(f"{actor['name']} ({actor['character']})")
            cast_str = ' | '.join(cast_info)
            
            # Extract genres
            genres = [genre['name'] for genre in data.get('genres', [])]
            genres_str = ', '.join(genres)
            
            # Extract production info
            prod_companies = data.get('production_companies', [])[:3]  # Top 3 companies
            companies_str = ', '.join([c['name'] for c in prod_companies])
            
            prod_countries = data.get('production_countries', [])
            countries_str = ', '.join([c['name'] for c in prod_countries])
            
            languages = data.get('spoken_languages', [])
            languages_str = ', '.join([lang['english_name'] for lang in languages])
            
            # Extract keywords
            keywords = data.get('keywords', {}).get('keywords', [])
            keywords_str = ', '.join([kw['name'] for kw in keywords[:10]])  # Top 10 keywords
            
            # Build URLs
            poster_url = f"https://image.tmdb.org/t/p/w500{data['poster_path']}" if data.get('poster_path') else None
            backdrop_url = f"https://image.tmdb.org/t/p/w1280{data['backdrop_path']}" if data.get('backdrop_path') else None
            
            # Calculate financial metrics
            budget = data.get('budget', 0) or 0
            revenue = data.get('revenue', 0) or 0
            profit = revenue - budget if budget > 0 and revenue > 0 else None
            roi_percentage = (profit / budget * 100) if budget > 0 and profit is not None else None
            
            # Extract year
            year = None
            release_date = data.get('release_date')
            if release_date:
                try:
                    year = int(release_date.split('-')[0])
                except:
                    pass
            
            # Get IMDb rating if IMDb ID is available
            imdb_id = data.get('imdb_id')
            imdb_rating, imdb_votes = self.get_imdb_rating(imdb_id)
            
            # Calculate movie quality score using IMDb rating if available
            primary_rating = imdb_rating if imdb_rating else data.get('vote_average')
            primary_votes = imdb_votes if imdb_votes else data.get('vote_count', 0)
            
            quality_score = self.calculate_quality_score(data, budget, revenue, primary_rating, primary_votes)
            
            # Skip movies with very low quality scores (poorly received movies)
            if quality_score < 3:
                rating_source = "IMDb" if imdb_rating else "TMDB"
                print(f"  Skipping poor quality movie: {data.get('title')} (score: {quality_score:.1f}/10, {rating_source}: {primary_rating}/10)")
                return None
            
            return {
                'tmdb_id': data.get('id'),
                'title': data.get('title'),
                'original_title': data.get('original_title'),
                'release_date': release_date,
                'year': year,
                'genres': genres_str,
                'director': director,
                'top_cast': cast_str,
                'plot_summary': data.get('overview'),
                'tagline': data.get('tagline'),
                'tmdb_rating': data.get('vote_average'),
                'imdb_rating': imdb_rating,
                'imdb_votes': imdb_votes,
                'vote_count': data.get('vote_count'),
                'popularity': data.get('popularity'),
                'runtime': data.get('runtime'),
                'budget': budget,
                'revenue': revenue,
                'profit': profit,
                'roi_percentage': roi_percentage,
                'poster_url': poster_url,
                'backdrop_url': backdrop_url,
                'imdb_id': data.get('imdb_id'),
                'original_language': data.get('original_language'),
                'production_companies': companies_str,
                'production_countries': countries_str,
                'spoken_languages': languages_str,
                'keywords': keywords_str,
                'adult': 1 if data.get('adult') else 0,
                'status': data.get('status'),
                'homepage': data.get('homepage'),
                'scraped_at': datetime.now().isoformat(),
                'data_quality_score': quality_score
            }
            
        except Exception as e:
            print(f"Error parsing movie {movie_id}: {e}")
            return None
    
    def calculate_quality_score(self, data, budget, revenue, primary_rating=None, primary_votes=None):
        """Calculate quality score using IMDb rating when available, TMDB as fallback"""
        score = 0
        
        # Use IMDb rating if available, otherwise TMDB
        rating = primary_rating if primary_rating else data.get('vote_average', 0)
        vote_count = primary_votes if primary_votes else data.get('vote_count', 0)
        
        # Rating Quality (3 points max) - IMDb scale is same as TMDB (0-10)
        if rating >= 8.5: score += 3      # Exceptional movies (IMDb 8.5+)
        elif rating >= 8.0: score += 2.8  # Excellent movies
        elif rating >= 7.5: score += 2.5  # Very good movies  
        elif rating >= 7.0: score += 2    # Good movies
        elif rating >= 6.5: score += 1.5  # Above average
        elif rating >= 6.0: score += 1    # Average movies
        elif rating >= 5.5: score += 0.5  # Below average
        # Below 5.5 gets 0 points (poor movies)
        
        # Vote Count (Popularity/Reliability) (2 points max)
        # IMDb generally has higher vote counts than TMDB
        if primary_rating:  # Using IMDb data
            if vote_count >= 100000: score += 2      # Very popular on IMDb
            elif vote_count >= 50000: score += 1.8   # Popular on IMDb
            elif vote_count >= 25000: score += 1.5   # Well-known on IMDb
            elif vote_count >= 10000: score += 1.2   # Decent recognition
            elif vote_count >= 5000: score += 1      # Some recognition
            elif vote_count >= 1000: score += 0.5    # Minimal recognition
        else:  # Using TMDB data
            if vote_count >= 5000: score += 2        # Very popular on TMDB
            elif vote_count >= 2000: score += 1.5    # Popular on TMDB
            elif vote_count >= 1000: score += 1      # Well-known on TMDB
            elif vote_count >= 500: score += 0.5     # Some recognition
        
        # Popularity Score from TMDB (2 points max)
        popularity = data.get('popularity', 0)
        if popularity >= 50: score += 2        # Highly popular
        elif popularity >= 25: score += 1.5    # Very popular
        elif popularity >= 15: score += 1      # Popular
        elif popularity >= 10: score += 0.5    # Moderately popular
        
        # Commercial Success (Financial Performance) (2 points max)
        if budget > 0 and revenue > 0:
            roi = (revenue - budget) / budget
            if roi >= 3.0: score += 2          # 300%+ ROI (huge success)
            elif roi >= 1.0: score += 1.5      # 100%+ ROI (profitable)
            elif roi >= 0.5: score += 1        # 50%+ ROI (decent success)
            elif roi >= 0: score += 0.5        # Break even or small profit
        
        # Data Completeness Bonus (1 point max)
        completeness = 0
        if data.get('overview'): completeness += 0.2
        if data.get('genres'): completeness += 0.2
        credits = data.get('credits', {})
        if credits.get('cast'): completeness += 0.2
        if credits.get('crew'): completeness += 0.2
        if data.get('poster_path'): completeness += 0.2
        score += completeness
        
        # Quality penalties
        if rating < 4.5 and vote_count > 1000:  # Widely disliked
            score = max(score - 2, 0)
        
        if vote_count < 100:  # Too few votes to be reliable
            score = max(score - 1, 0)
        
        return min(10, max(0, score))
    
    def get_movie_reviews(self, movie_id, max_reviews=10):
        """Get high-quality reviews"""
        url = f"{self.base_url}/movie/{movie_id}/reviews"
        
        all_reviews = []
        page = 1
        
        while len(all_reviews) < max_reviews and page <= 3:  # Max 3 pages
            params = {'page': page}
            data = self.make_request(url, params)
            
            if not data or not data.get('results'):
                break
            
            for review in data.get('results', []):
                if len(all_reviews) >= max_reviews:
                    break
                
                content = review.get('content', '')
                
                # Filter for quality reviews (at least 100 characters)
                if len(content) >= 100:
                    author_details = review.get('author_details', {})
                    
                    all_reviews.append({
                        'tmdb_review_id': review.get('id'),
                        'movie_id': movie_id,
                        'author': review.get('author'),
                        'author_rating': author_details.get('rating'),
                        'content': content,
                        'content_length': len(content),
                        'created_at': review.get('created_at'),
                        'language': 'en',  # TMDB reviews are mostly English
                        'scraped_at': datetime.now().isoformat()
                    })
            
            page += 1
        
        return all_reviews
    
    def save_movie(self, movie_data):
        """Save movie to database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            columns = list(movie_data.keys())
            placeholders = ', '.join(['?' for _ in columns])
            column_names = ', '.join(columns)
            
            cursor.execute(f'''
                INSERT OR REPLACE INTO movies ({column_names})
                VALUES ({placeholders})
            ''', list(movie_data.values()))
            
            conn.commit()
        except Exception as e:
            print(f"Error saving movie: {e}")
        finally:
            conn.close()
    
    def save_reviews(self, reviews):
        """Save reviews to database"""
        if not reviews:
            return
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            for review in reviews:
                columns = list(review.keys())
                placeholders = ', '.join(['?' for _ in columns])
                column_names = ', '.join(columns)
                
                cursor.execute(f'''
                    INSERT OR REPLACE INTO reviews ({column_names})
                    VALUES ({placeholders})
                ''', list(review.values()))
            
            conn.commit()
        except Exception as e:
            print(f"Error saving reviews: {e}")
        finally:
            conn.close()
    
    def movie_exists(self, tmdb_id):
        """Check if movie exists"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM movies WHERE tmdb_id = ?", (tmdb_id,))
        exists = cursor.fetchone() is not None
        conn.close()
        return exists
    
    def scrape_top_movies_for_years(self, years, movies_per_year=100, reviews_per_movie=8):
        """Scrape top popular movies for specified years"""
        total_movies = 0
        
        for year in years:
            print(f"\n=== SCRAPING YEAR {year} ===")
            
            # Get top movies for this year
            top_movies = self.get_top_movies_by_year(year, movies_per_year)
            
            year_count = 0
            for i, movie in enumerate(top_movies, 1):
                movie_id = movie.get('id')
                title = movie.get('title', 'Unknown')
                
                if self.movie_exists(movie_id):
                    print(f"  [{i:3d}] Skipping {title} (exists)")
                    continue
                
                print(f"  [{i:3d}] Scraping: {title}")
                
                # Get detailed movie data
                movie_details = self.get_movie_details(movie_id)
                
                if movie_details:
                    self.save_movie(movie_details)
                    
                    # Get reviews
                    reviews = self.get_movie_reviews(movie_id, reviews_per_movie)
                    if reviews:
                        self.save_reviews(reviews)
                        rating_display = f"IMDb: {movie_details['imdb_rating']}/10" if movie_details['imdb_rating'] else f"TMDB: {movie_details['tmdb_rating']}/10"
                        print(f"       Saved with {len(reviews)} reviews | Quality: {movie_details['data_quality_score']:.1f}/10 | {rating_display}")
                    else:
                        rating_display = f"IMDb: {movie_details['imdb_rating']}/10" if movie_details['imdb_rating'] else f"TMDB: {movie_details['tmdb_rating']}/10"
                        print(f"       Saved (no reviews) | Quality: {movie_details['data_quality_score']:.1f}/10 | {rating_display}")
                    
                    year_count += 1
                    total_movies += 1
                else:
                    print(f"       Failed to get details")
                
                # Small delay
                time.sleep(0.1)
            
            print(f"Year {year} completed: {year_count} movies scraped")
        
        print(f"\nTOTAL SCRAPED: {total_movies} movies")
        return total_movies
    
    def get_stats(self):
        """Show comprehensive statistics"""
        conn = sqlite3.connect(self.db_path)
        
        try:
            # Basic counts
            movie_count = pd.read_sql_query("SELECT COUNT(*) as count FROM movies", conn).iloc[0]['count']
            review_count = pd.read_sql_query("SELECT COUNT(*) as count FROM reviews", conn).iloc[0]['count']
            
            # Financial stats
            financial_stats = pd.read_sql_query("""
                SELECT 
                    COUNT(CASE WHEN budget > 0 THEN 1 END) as movies_with_budget,
                    COUNT(CASE WHEN revenue > 0 THEN 1 END) as movies_with_revenue,
                    AVG(budget) as avg_budget,
                    AVG(revenue) as avg_revenue,
                    AVG(profit) as avg_profit,
                    AVG(roi_percentage) as avg_roi
                FROM movies
                WHERE budget > 0 AND revenue > 0
            """, conn).iloc[0]
            
            # Quality distribution
            quality_stats = pd.read_sql_query("""
                SELECT data_quality_score, COUNT(*) as count
                FROM movies
                GROUP BY data_quality_score
                ORDER BY data_quality_score DESC
            """, conn)
            
            # Top movies by year
            year_stats = pd.read_sql_query("""
                SELECT year, COUNT(*) as count, AVG(tmdb_rating) as avg_rating
                FROM movies
                WHERE year IS NOT NULL
                GROUP BY year
                ORDER BY year DESC
            """, conn)
            
            # Top rated movies (showing both IMDb and TMDB ratings)
            top_movies = pd.read_sql_query("""
                SELECT title, year, tmdb_rating, imdb_rating, imdb_votes, vote_count, budget, revenue
                FROM movies
                WHERE (imdb_rating IS NOT NULL OR tmdb_rating IS NOT NULL) 
                ORDER BY 
                    CASE 
                        WHEN imdb_rating IS NOT NULL THEN imdb_rating 
                        ELSE tmdb_rating 
                    END DESC
                LIMIT 10
            """, conn)
            
            print("\n" + "="*60)
            print("DATABASE STATISTICS - POPULAR MOVIES")
            print("="*60)
            print(f"Total Movies: {movie_count:,}")
            print(f"Total Reviews: {review_count:,}")
            print(f"Avg Reviews per Movie: {review_count/movie_count:.1f}" if movie_count > 0 else "")
            
            print(f"\nFINANCIAL DATA COVERAGE:")
            print(f"Movies with Budget: {financial_stats['movies_with_budget']:,}")
            print(f"Movies with Revenue: {financial_stats['movies_with_revenue']:,}")
            if financial_stats['avg_budget']:
                print(f"Average Budget: ${financial_stats['avg_budget']:,.0f}")
                print(f"Average Revenue: ${financial_stats['avg_revenue']:,.0f}")
                print(f"Average Profit: ${financial_stats['avg_profit']:,.0f}")
                print(f"Average ROI: {financial_stats['avg_roi']:.1f}%")
            
            print(f"\nDATA QUALITY SCORES:")
            for _, row in quality_stats.head(5).iterrows():
                print(f"  Score {row['data_quality_score']}/10: {row['count']} movies")
            
            print(f"\nMOVIES BY YEAR:")
            for _, row in year_stats.head(10).iterrows():
                print(f"  {row['year']}: {row['count']} movies (avg rating: {row['avg_rating']:.1f})")
            
            print(f"\nTOP RATED MOVIES:")
            for _, row in top_movies.iterrows():
                budget_str = f"${row['budget']:,}" if row['budget'] else "N/A"
                revenue_str = f"${row['revenue']:,}" if row['revenue'] else "N/A"
                
                # Show both ratings if available
                if row['imdb_rating'] and row['tmdb_rating']:
                    rating_str = f"IMDb: {row['imdb_rating']}/10 | TMDB: {row['tmdb_rating']}/10"
                    votes_str = f"IMDb votes: {row['imdb_votes']:,} | TMDB votes: {row['vote_count']:,}"
                elif row['imdb_rating']:
                    rating_str = f"IMDb: {row['imdb_rating']}/10"
                    votes_str = f"IMDb votes: {row['imdb_votes']:,}"
                else:
                    rating_str = f"TMDB: {row['tmdb_rating']}/10"
                    votes_str = f"TMDB votes: {row['vote_count']:,}"
                
                print(f"  {row['title']} ({row['year']}) - {rating_str}")
                print(f"    Budget: {budget_str} | Revenue: {revenue_str} | {votes_str}")
            
        except Exception as e:
            print(f"Stats error: {e}")
        finally:
            conn.close()
    
    def export_to_csv(self, filename=None):
        """Export to CSV with quality filtering"""
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"popular_movies_{timestamp}"
        
        conn = sqlite3.connect(self.db_path)
        
        try:
            # Export high-quality movies only (raised threshold)
            movies_df = pd.read_sql_query("""
                SELECT * FROM movies 
                WHERE data_quality_score >= 5.0 
                ORDER BY data_quality_score DESC, tmdb_rating DESC, popularity DESC
            """, conn)
            
            reviews_df = pd.read_sql_query("""
                SELECT r.* FROM reviews r
                JOIN movies m ON r.movie_id = m.tmdb_id
                WHERE m.data_quality_score >= 5.0
                ORDER BY r.content_length DESC
            """, conn)
            
            movies_csv = f"{filename}_movies.csv"
            reviews_csv = f"{filename}_reviews.csv"
            
            movies_df.to_csv(movies_csv, index=False)
            reviews_df.to_csv(reviews_csv, index=False)
            
            print(f"\nExported {len(movies_df)} high-quality movies to {movies_csv}")
            print(f"Exported {len(reviews_df)} quality reviews to {reviews_csv}")
            
        except Exception as e:
            print(f"Export error: {e}")
        finally:
            conn.close()

# Main execution
if __name__ == "__main__":
    API_KEY = "eb8cc8c298e9989f93240b41715a65dd"
    
    # OMDb API Key (optional but recommended for IMDb ratings)
    # Get free key at: http://www.omdbapi.com/apikey.aspx
    OMDB_KEY = "e08556c3"  # Replace with your OMDb API key for IMDb ratings
    
    print("Initializing Popular Movie Scraper...")
    if OMDB_KEY:
        print("OMDb API key detected - will use IMDb ratings")
    else:
        print("No OMDb key - will use TMDB ratings (consider getting OMDb key for better quality assessment)")
    
    scraper = PopularMovieScraper(API_KEY, omdb_api_key=OMDB_KEY)
    
    try:
        # Focus on recent years with top movies only
        years_to_scrape = [2024, 2023, 2022, 2021, 2020, 2019]
        
        # Scrape top 100 most popular movies per year
        scraper.scrape_top_movies_for_years(
            years=years_to_scrape,
            movies_per_year=100,  # Top 100 per year
            reviews_per_movie=8   # Quality reviews
        )
        
        # Show statistics
        scraper.get_stats()
        
        # Export high-quality data
        scraper.export_to_csv()
        
        print("\nScraping completed successfully!")
        print("Data contains only popular, high-quality movies with complete information.")
        
    except KeyboardInterrupt:
        print("\nScraping interrupted by user")
        scraper.get_stats()
        scraper.export_to_csv()
    except Exception as e:
        print(f"\nError: {e}")
        scraper.get_stats()
        scraper.export_to_csv()