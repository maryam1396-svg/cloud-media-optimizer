
from fastapi import FastAPI, UploadFile, File
from fastapi.responses import JSONResponse
from PIL import Image
import os
import uuid
import cloudinary
import cloudinary.uploader
from dotenv import load_dotenv
 
# .env file se secrets load karein
load_dotenv()
 
cloudinary.config(
    cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
    api_key=os.getenv("CLOUDINARY_API_KEY"),
    api_secret=os.getenv("CLOUDINARY_API_SECRET"),
    secure=True
)
 
app = FastAPI(title="Cloud Media Optimizer")
 
# Storage folders (Step 1: local. Step 2 mein S3 se replace karenge)
BASE_DIR = "storage"
ORIGINAL_DIR = os.path.join(BASE_DIR, "original")
COMPRESSED_DIR = os.path.join(BASE_DIR, "compressed")
THUMBNAIL_DIR = os.path.join(BASE_DIR, "thumbnails")
 
for folder in [ORIGINAL_DIR, COMPRESSED_DIR, THUMBNAIL_DIR]:
    os.makedirs(folder, exist_ok=True)
 
# Config
COMPRESSED_QUALITY = 60        # 1-95, chota number = zyada compression
THUMBNAIL_SIZE = (200, 200)
RESIZE_MAX_WIDTH = 1080        # compressed version ki max width
 
 
@app.post("/upload")
async def upload_image(file: UploadFile = File(...)):
    # 1. Unique filename banayein (taake overwrite na ho)
    ext = file.filename.split(".")[-1]
    unique_name = f"{uuid.uuid4().hex}.{ext}"
 
    # 2. Original save karein
    original_path = os.path.join(ORIGINAL_DIR, unique_name)
    contents = await file.read()
    with open(original_path, "wb") as f:
        f.write(contents)
 
    # 3. Image open karein Pillow se
    img = Image.open(original_path)
    img = img.convert("RGB")  # PNG-with-alpha issues avoid karne ke liye
 
    # 4. Compressed + resized version
    compressed_img = img.copy()
    if compressed_img.width > RESIZE_MAX_WIDTH:
        ratio = RESIZE_MAX_WIDTH / compressed_img.width
        new_size = (RESIZE_MAX_WIDTH, int(compressed_img.height * ratio))
        compressed_img = compressed_img.resize(new_size)
 
    compressed_path = os.path.join(COMPRESSED_DIR, unique_name)
    compressed_img.save(compressed_path, quality=COMPRESSED_QUALITY, optimize=True)
 
    # 5. Thumbnail version
    thumb_img = img.copy()
    thumb_img.thumbnail(THUMBNAIL_SIZE)
    thumbnail_path = os.path.join(THUMBNAIL_DIR, unique_name)
    thumb_img.save(thumbnail_path, quality=70, optimize=True)
 
    # 6. File sizes (before/after compare karne ke liye)
    original_size_kb = round(os.path.getsize(original_path) / 1024, 1)
    compressed_size_kb = round(os.path.getsize(compressed_path) / 1024, 1)
    thumbnail_size_kb = round(os.path.getsize(thumbnail_path) / 1024, 1)
 
    # 7. Cloudinary pe upload karein (compressed + thumbnail)
    compressed_upload = cloudinary.uploader.upload(
        compressed_path,
        folder="cloud-media-optimizer/compressed",
        public_id=unique_name
    )
    thumbnail_upload = cloudinary.uploader.upload(
        thumbnail_path,
        folder="cloud-media-optimizer/thumbnails",
        public_id=unique_name
    )
 
    return JSONResponse({
        "message": "Image processed and uploaded to Cloudinary",
        "original": {"path": original_path, "size_kb": original_size_kb},
        "compressed": {
            "size_kb": compressed_size_kb,
            "cloud_url": compressed_upload["secure_url"],
        },
        "thumbnail": {
            "size_kb": thumbnail_size_kb,
            "cloud_url": thumbnail_upload["secure_url"],
        },
    })
 
 
@app.get("/")
def home():
      return {"status": "Cloud Media Optimizer is running 🚀"}