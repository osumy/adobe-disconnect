import requests
from bs4 import BeautifulSoup

# Channel ID: change this to the one you want
CHANNEL_ID = "example"

def convert_persian_digits(text: str) -> int:
    """Convert Persian/Arabic digits to an integer."""
    persian_digits = "۰۱۲۳۴۵۶۷۸۹"
    english_digits = "0123456789"
    translation_table = str.maketrans(persian_digits, english_digits)
    return int(text.translate(translation_table))

def get_channel_stats(channel_id: str):
    url = f"https://www.namasha.com/{channel_id}/playlists"
    headers = {
        "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/120.0.0.0 Safari/537.36")
    }

    resp = requests.get(url, headers=headers, timeout=15)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")

    # Select all <span> elements inside a <div> with class "playlist-count"
    count_spans = soup.select("div.playlist-count > span")
    if not count_spans:
        print("No playlists found on this page.")
        return

    video_counts = []
    for span in count_spans:
        try:
            num = convert_persian_digits(span.get_text(strip=True))
            video_counts.append(num)
        except (ValueError, AttributeError):
            # Skip any value that can't be converted
            continue

    total_videos = sum(video_counts)
    playlist_count = len(video_counts)
    average_videos = total_videos / playlist_count if playlist_count else 0

    # Display results (English only)
    print(f"Channel: {channel_id}")
    print(f"Number of playlists: {playlist_count}")
    print(f"Total videos: {total_videos}")
    print(f"Average videos per playlist: {average_videos:.2f}")

if __name__ == "__main__":
    get_channel_stats(CHANNEL_ID)
