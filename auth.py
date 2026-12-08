import json
import os
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

VIDEO_ID = "itDp9jFgSBw"
SCOPES = ["https://www.googleapis.com/auth/youtube.force-ssl"]


def get_authenticated_service():
    """Loads credentials from token.json (or TOKEN_JSON env) and refreshes if expired."""
    token_data = os.environ.get("TOKEN_JSON")
    if token_data:
        creds_info = json.loads(token_data)
        creds = Credentials.from_authorized_user_info(creds_info, SCOPES)
    elif os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    else:
        raise FileNotFoundError(
            "Neither TOKEN_JSON environment variable nor token.json file was found."
        )

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        with open("token.json", "w") as token_file:
            token_file.write(creds.to_json())

    return build("youtube", "v3", credentials=creds)


def get_latest_commenter(youtube, video_id):
    """Fetches the display name of the most recent top-level commenter."""
    try:
        response = (
            youtube.commentThreads()
            .list(
                part="snippet",
                videoId=video_id,
                order="time",
                maxResults=1,
                textFormat="plainText",
            )
            .execute()
        )
        items = response.get("items", [])
        if items:
            return items[0]["snippet"]["topLevelComment"]["snippet"]["authorDisplayName"]
    except Exception as e:
        print(f"Could not fetch latest comment: {e}")
    return "You"


def main():
    youtube = get_authenticated_service()

    # 1. Fetch current video snippet and statistics
    video_response = (
        youtube.videos()
        .list(part="snippet,statistics", id=VIDEO_ID)
        .execute()
    )

    items = video_response.get("items", [])
    if not items:
        raise ValueError(f"Video with ID '{VIDEO_ID}' was not found.")

    video = items[0]
    snippet = video["snippet"]
    stats = video["statistics"]

    views = int(stats.get("viewCount", 0))
    likes = int(stats.get("likeCount", 0))
    latest_commenter = get_latest_commenter(youtube, VIDEO_ID)

    # 2. Build the dynamic title (YouTube max limit is 100 characters)
    new_title = (
        f"Watch It Grow with every view {views:,} Views, {likes:,} Likes & Latest Comment by {latest_commenter}"
    )[:100]

    # 3. Preserve existing description and append live stats
    base_description = snippet.get("description", "").split("\n\n--- LIVE STATS ---")[0]
    new_description = (
        f"{base_description}\n\n--- LIVE STATS ---\n"
        f"Views: {views:,}\n"
        f"Likes: {likes:,}\n"
        f"Latest Commenter: {latest_commenter}"
    )

    # 4. Update the video on YouTube (categoryId is required by the API)
    update_body = {
        "id": VIDEO_ID,
        "snippet": {
            "title": new_title,
            "description": new_description,
            "categoryId": snippet["categoryId"],
        },
    }

    if "tags" in snippet:
        update_body["snippet"]["tags"] = snippet["tags"]

    youtube.videos().update(part="snippet", body=update_body).execute()
    print(f"Successfully updated title to: {new_title}")


if __name__ == "__main__":
    main()
