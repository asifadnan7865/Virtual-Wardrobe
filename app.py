import os
from datetime import datetime
from flask import Flask, request, redirect, url_for, render_template, flash
from werkzeug.utils import secure_filename
from pymongo import MongoClient

# ---------- App config ----------
app = Flask(__name__)
app.secret_key = "dev-secret"  # for flash messages

# uploads
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

# ---------- Database ----------
# Use docker hostname "mongo" by default. Overridable via MONGO_URI env.
MONGO_URI = os.getenv("MONGO_URI", "mongodb://mongo:27017/wardrobe")
client = MongoClient(MONGO_URI)
db = client.get_database()  # uses DB name from URI (wardrobe)

users_col = db.users
items_col = db.items
outfits_col = db.outfits

# ---------- Routes ----------
@app.route("/")
def index():
    stats = {
        "users": users_col.count_documents({}),
        "items": items_col.count_documents({}),
        "outfits": outfits_col.count_documents({}),
    }
    return render_template("index.html", stats=stats)

# ---- Users ----
@app.route("/users/add", methods=["GET", "POST"])
def add_user():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        if not name or not email:
            flash("Name and Email are required.", "error")
            return redirect(url_for("add_user"))
        users_col.insert_one({"name": name, "email": email, "created_at": datetime.utcnow()})
        flash("User added.", "success")
        return redirect(url_for("list_users"))
    return render_template("add_user.html")

@app.route("/users")
def list_users():
    users = list(users_col.find().sort("created_at", -1))
    return render_template("list_users.html", users=users)

# ---- Wardrobe (items) ----
@app.route("/wardrobe/add", methods=["GET", "POST"])
def add_item():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "").strip()
        color = request.form.get("color", "").strip()
        tags = [t.strip() for t in request.form.get("tags", "").split(",") if t.strip()]

        if not name or not category:
            flash("Name and Category are required.", "error")
            return redirect(url_for("add_item"))

        image_filename = None
        file = request.files.get("image")
        if file and file.filename:
            if not allowed_file(file.filename):
                flash("Invalid image type. Allowed: png, jpg, jpeg, gif, webp", "error")
                return redirect(url_for("add_item"))
            safe_name = secure_filename(file.filename)
            # make filename unique
            root, ext = os.path.splitext(safe_name)
            safe_name = f"{root}_{int(datetime.utcnow().timestamp())}{ext}"
            file.save(os.path.join(app.config["UPLOAD_FOLDER"], safe_name))
            image_filename = safe_name

        items_col.insert_one({
            "name": name,
            "category": category,
            "color": color,
            "tags": tags,
            "image": image_filename,
            "created_at": datetime.utcnow()
        })
        flash("Item added to wardrobe.", "success")
        return redirect(url_for("view_wardrobe"))

    return render_template("add_cloth.html")

@app.route("/wardrobe")
def view_wardrobe():
    items = list(items_col.find().sort("created_at", -1))
    return render_template("view_wardrobe.html", items=items)

# ---- Outfits ----
@app.route("/outfits/create", methods=["GET", "POST"])
def create_outfit():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        selected = request.form.getlist("item_ids")
        if not name or not selected:
            flash("Outfit name and at least one item are required.", "error")
            return redirect(url_for("create_outfit"))
        outfits_col.insert_one({
            "name": name,
            "item_ids": selected,
            "created_at": datetime.utcnow()
        })
        flash("Outfit created.", "success")
        return redirect(url_for("list_outfits"))

    items = list(items_col.find().sort("created_at", -1))
    return render_template("create_outfit.html", items=items)

@app.route("/outfits")
def list_outfits():
    from bson import ObjectId

    outfits = list(outfits_col.find().sort("created_at", -1))
    outfits_view = []

    for o in outfits:
        outfit_items = []
        for it in items_col.find():
            if str(it["_id"]) in o.get("item_ids", []):
                outfit_items.append(it)

        outfits_view.append({
            "_id": o["_id"],
            "name": o.get("name"),
            "items_list": outfit_items   # ✅ SEND as "items_list"
        })

    return render_template("list_outfits.html", outfits=outfits_view)

# ---- Simple delete helpers (for demo) ----
@app.route("/items/<item_id>/delete", methods=["POST"])
def delete_item(item_id):
    from bson import ObjectId
    items_col.delete_one({"_id": ObjectId(item_id)})
    flash("Item deleted.", "success")
    return redirect(url_for("view_wardrobe"))

@app.route("/users/<user_id>/delete", methods=["POST"])
def delete_user(user_id):
    from bson import ObjectId
    users_col.delete_one({"_id": ObjectId(user_id)})
    flash("User deleted.", "success")
    return redirect(url_for("list_users"))

@app.route("/outfits/<outfit_id>/delete", methods=["POST"])
def delete_outfit(outfit_id):
    from bson import ObjectId
    outfits_col.delete_one({"_id": ObjectId(outfit_id)})
    flash("Outfit deleted.", "success")
    return redirect(url_for("list_outfits"))

# ---------- Start ----------
if __name__ == "__main__":
    # runs in docker on port 5000
    app.run(host="0.0.0.0", port=5000)
