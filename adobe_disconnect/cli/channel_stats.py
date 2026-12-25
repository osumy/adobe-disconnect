import requests
from bs4 import BeautifulSoup


def convert_persian_digits(text: str) -> int:
    """Convert Persian/Arabic digits to an integer."""
    return int(text.replace("٬", "").replace(",", ""))


def get_channel_stats(channel_id: str):
    url = f"https://www.namasha.com/{channel_id}/playlists"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        )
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
    from argparse import ArgumentParser

    parser = ArgumentParser(description="Count videos in Namasha playlists")
    parser.add_argument("channel")
    get_channel_stats(parser.parse_args().channel)
