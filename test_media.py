from services.media_service import MediaService


service = MediaService()

results = service.search_photos(
    "wooden house entrance"
)

for item in results:

    print(item.tags)
    print(item.source_url)

if results:

    path = service.download(
        results[0],
        "output/test_media"
    )

    print("Downloaded:", path)