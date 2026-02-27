clear
source ../../.env  # loads GOOGLE_LENS_SOCS and GOOGLE_LENS_ENID
IMAGE_PATH="../../test_resources/fixtures/images/example_image.jpg"
curl -i -X POST "https://lens.google.com/v3/upload" \
  -b "SOCS=$GOOGLE_LENS_SOCS" \
  -H 'User-Agent: Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36' \
  -F "encoded_image=@$IMAGE_PATH" \
