import os
import sqlite3
from datetime import datetime

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from werkzeug.utils import secure_filename
from werkzeug.security import check_password_hash, generate_password_hash
from config import Config

app = Flask(__name__)
app.config.from_object(Config)
app.secret_key = Config.SECRET_KEY

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database", "flavorshare.db")


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn
Flask>=3.0,<4.0
gunicorn

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = get_db_connection()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS recipes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            cooking_time TEXT NOT NULL,
            difficulty TEXT NOT NULL,
            ingredients TEXT NOT NULL,
            instructions TEXT NOT NULL,
            user_id INTEGER,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS favorites (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            recipe_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(user_id, recipe_id)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS likes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            recipe_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(user_id, recipe_id)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            recipe_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            comment TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )

    recipe_columns = conn.execute("PRAGMA table_info(recipes)").fetchall()
    if not any(column[1] == "user_id" for column in recipe_columns):
        conn.execute("ALTER TABLE recipes ADD COLUMN user_id INTEGER")

    if not any(column[1] == "category" for column in recipe_columns):
        conn.execute("ALTER TABLE recipes ADD COLUMN category TEXT")

    if not any(column[1] == "image_filename" for column in recipe_columns):
        conn.execute("ALTER TABLE recipes ADD COLUMN image_filename TEXT")

    conn.commit()

    existing_count = conn.execute("SELECT COUNT(*) AS count FROM recipes").fetchone()["count"]
    if existing_count == 0:
        sample_recipes = [
            (
                "Spicy Garlic Pasta",
                "A quick bowl of pasta with garlic, chili, and a silky sauce.",
                "20 min",
                "Easy",
                "200g spaghetti\n2 tbsp olive oil\n3 garlic cloves\n1 chili\nSalt and pepper",
                "1. Boil the spaghetti until al dente.\n2. Sauté garlic and chili in olive oil.\n3. Toss the pasta through the sauce and season well.",
            ),
            (
                "Crispy Herb Chicken",
                "Golden roasted chicken with herbs and a bright citrus finish.",
                "35 min",
                "Medium",
                "400g chicken thighs\n1 tbsp olive oil\n1 tsp rosemary\n1 tsp thyme\n1 lemon",
                "1. Rub the chicken with oil and herbs.\n2. Roast until golden and cooked through.\n3. Finish with lemon juice before serving.",
            ),
            (
                "Vegetable Stir-Fry",
                "Colorful vegetables tossed in a savory sauce for a fast weeknight meal.",
                "15 min",
                "Easy",
                "1 bell pepper\n1 carrot\n1 broccoli head\n2 tbsp soy sauce\n1 tbsp sesame oil",
                "1. Slice the vegetables into bite-size pieces.\n2. Stir-fry them in sesame oil over high heat.\n3. Add soy sauce and cook until glossy and tender.",
            ),
            (
                "Berry Yogurt Parfait",
                "A layered dessert that combines creamy yogurt, berries, and granola.",
                "10 min",
                "Easy",
                "2 cups yogurt\n1 cup mixed berries\n1 cup granola\n1 tbsp honey",
                "1. Layer yogurt, berries, and granola in a glass.\n2. Repeat until the glass is full.\n3. Finish with honey and serve chilled.",
            ),
        ]
        conn.executemany(
            """
            INSERT INTO recipes (title, description, cooking_time, difficulty, ingredients, instructions, user_id)
            VALUES (?, ?, ?, ?, ?, ?, NULL)
            """,
            sample_recipes,
        )
        conn.commit()

    conn.close()


init_db()


@app.context_processor
def inject_user():
    return {"user": session.get("user")}


@app.route("/")
def home():
    return render_template("index.html", user=session.get("user"))


@app.route("/recipes")
def recipes():
    query = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    conn = get_db_connection()

    sql = "SELECT recipes.*, users.name AS creator_name FROM recipes LEFT JOIN users ON recipes.user_id = users.id WHERE 1=1"
    params = []
    if query:
        sql += " AND (recipes.title LIKE ? OR recipes.description LIKE ?)"
        like_query = f"%{query}%"
        params.extend([like_query, like_query])
    if category:
        sql += " AND recipes.category = ?"
        params.append(category)
    sql += " ORDER BY recipes.id"

    recipe_list = conn.execute(sql, params).fetchall()
    conn.close()
    return render_template("recipes.html", recipes=recipe_list, query=query, category=category, user=session.get("user"))


@app.route("/recipe/<int:recipe_id>")
def recipe_detail(recipe_id):
    conn = get_db_connection()
    recipe = conn.execute(
        "SELECT recipes.*, users.name AS creator_name FROM recipes LEFT JOIN users ON recipes.user_id = users.id WHERE recipes.id = ?",
        (recipe_id,),
    ).fetchone()
    comments = conn.execute(
        "SELECT comments.*, users.name AS username FROM comments JOIN users ON comments.user_id = users.id WHERE recipe_id = ? ORDER BY comments.id DESC",
        (recipe_id,),
    ).fetchall()
    like_count = conn.execute("SELECT COUNT(*) AS count FROM likes WHERE recipe_id = ?", (recipe_id,)).fetchone()["count"]
    user_has_liked = False
    user_has_saved = False
    if session.get("user"):
        user_has_liked = conn.execute("SELECT 1 FROM likes WHERE recipe_id = ? AND user_id = ?", (recipe_id, session["user"]["id"])).fetchone() is not None
        user_has_saved = conn.execute("SELECT 1 FROM favorites WHERE recipe_id = ? AND user_id = ?", (recipe_id, session["user"]["id"])).fetchone() is not None
    conn.close()
    if recipe is None:
        abort(404)
    return render_template("recipe_detail.html", recipe=recipe, comments=comments, like_count=like_count, user_has_liked=user_has_liked, user_has_saved=user_has_saved, user=session.get("user"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not name or not email or not password or not confirm_password:
            return render_template("register.html", error="Please fill in all fields.", user=session.get("user"))

        if password != confirm_password:
            return render_template("register.html", error="Passwords do not match.", user=session.get("user"))

        conn = get_db_connection()
        existing_user = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing_user:
            conn.close()
            return render_template("register.html", error="An account with this email already exists.", user=session.get("user"))

        password_hash = generate_password_hash(password)
        conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            (name, email, password_hash),
        )
        conn.commit()
        conn.close()
        flash("Registration successful. Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html", user=session.get("user"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db_connection()
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user"] = {"id": user["id"], "name": user["name"], "email": user["email"]}
            flash("Welcome back!", "success")
            return redirect(url_for("home"))

        return render_template("login.html", error="Invalid email or password.", user=session.get("user"))

    return render_template("login.html", user=session.get("user"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.route("/add-recipe", methods=["GET", "POST"])
def add_recipe():
    if not session.get("user"):
        return redirect(url_for("login"))

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        cooking_time = request.form.get("cooking_time", "").strip()
        difficulty = request.form.get("difficulty", "").strip()
        ingredients = request.form.get("ingredients", "").strip()
        instructions = request.form.get("instructions", "").strip()

        if not all([title, description, cooking_time, difficulty, ingredients, instructions]):
            return render_template(
                "add_recipe.html",
                error="Please fill in all required fields.",
                user=session.get("user"),
            )

        image_file = request.files.get("image")
        image_filename = None
        if image_file and image_file.filename:
            allowed_extensions = {"jpg", "jpeg", "png", "webp"}
            max_size_bytes = 2 * 1024 * 1024
            filename = secure_filename(image_file.filename)
            file_extension = filename.rsplit(".", 1)[1].lower() if "." in filename else ""
            if file_extension not in allowed_extensions:
                return render_template(
                    "add_recipe.html",
                    error="Only JPG, JPEG, PNG, and WEBP images are allowed.",
                    user=session.get("user"),
                )
            image_file.stream.seek(0, os.SEEK_END)
            file_size = image_file.stream.tell()
            image_file.stream.seek(0)
            if file_size > max_size_bytes:
                return render_template(
                    "add_recipe.html",
                    error="Image size must be 2MB or less.",
                    user=session.get("user"),
                )
            upload_folder = os.path.join(BASE_DIR, "static", "uploads")
            os.makedirs(upload_folder, exist_ok=True)
            image_filename = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{filename}"
            image_path = os.path.join(upload_folder, image_filename)
            image_file.save(image_path)

        category = request.form.get("category", "").strip() or "General"

        conn = get_db_connection()
        cursor = conn.execute(
            """
            INSERT INTO recipes (title, description, cooking_time, difficulty, ingredients, instructions, user_id, category, image_filename)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (title, description, cooking_time, difficulty, ingredients, instructions, session["user"]["id"], category, image_filename),
        )
        conn.commit()
        recipe_id = cursor.lastrowid
        conn.close()

        flash("Recipe added successfully!", "success")
        return redirect(url_for("recipe_detail", recipe_id=recipe_id))

    return render_template("add_recipe.html", user=session.get("user"))


@app.route("/toggle-favorite/<int:recipe_id>", methods=["POST"])
def toggle_favorite(recipe_id):
    if not session.get("user"):
        return redirect(url_for("login"))

    conn = get_db_connection()
    existing = conn.execute("SELECT id FROM favorites WHERE user_id = ? AND recipe_id = ?", (session["user"]["id"], recipe_id)).fetchone()
    if existing:
        conn.execute("DELETE FROM favorites WHERE id = ?", (existing["id"],))
        flash("Recipe removed from saved recipes.", "success")
    else:
        conn.execute(
            "INSERT INTO favorites (user_id, recipe_id, created_at) VALUES (?, ?, ?)",
            (session["user"]["id"], recipe_id, datetime.utcnow().isoformat()),
        )
        flash("Recipe saved to your favorites.", "success")
    conn.commit()
    conn.close()
    return redirect(request.referrer or url_for("recipes"))


@app.route("/toggle-like/<int:recipe_id>", methods=["POST"])
def toggle_like(recipe_id):
    if not session.get("user"):
        return redirect(url_for("login"))

    conn = get_db_connection()
    existing = conn.execute("SELECT id FROM likes WHERE user_id = ? AND recipe_id = ?", (session["user"]["id"], recipe_id)).fetchone()
    if existing:
        conn.execute("DELETE FROM likes WHERE id = ?", (existing["id"],))
        flash("Like removed.", "success")
    else:
        conn.execute(
            "INSERT INTO likes (user_id, recipe_id, created_at) VALUES (?, ?, ?)",
            (session["user"]["id"], recipe_id, datetime.utcnow().isoformat()),
        )
        flash("Recipe liked.", "success")
    conn.commit()
    conn.close()
    return redirect(request.referrer or url_for("recipes"))


@app.route("/comment/<int:recipe_id>", methods=["POST"])
def add_comment(recipe_id):
    if not session.get("user"):
        return redirect(url_for("login"))

    comment_text = request.form.get("comment", "").strip()
    if comment_text:
        conn = get_db_connection()
        conn.execute(
            "INSERT INTO comments (recipe_id, user_id, comment, created_at) VALUES (?, ?, ?, ?)",
            (recipe_id, session["user"]["id"], comment_text, datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")),
        )
        conn.commit()
        conn.close()
        flash("Comment added.", "success")
    return redirect(url_for("recipe_detail", recipe_id=recipe_id))


@app.route("/saved-recipes")
def saved_recipes():
    if not session.get("user"):
        return redirect(url_for("login"))

    conn = get_db_connection()
    saved = conn.execute(
        "SELECT recipes.*, users.name AS creator_name FROM favorites JOIN recipes ON favorites.recipe_id = recipes.id LEFT JOIN users ON recipes.user_id = users.id WHERE favorites.user_id = ? ORDER BY favorites.id DESC",
        (session["user"]["id"],),
    ).fetchall()
    conn.close()
    return render_template("saved_recipes.html", saved=saved, user=session.get("user"))


@app.route("/profile")
def profile():
    if not session.get("user"):
        return redirect(url_for("login"))

    conn = get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (session["user"]["id"],)).fetchone()
    created = conn.execute(
        "SELECT recipes.*, users.name AS creator_name FROM recipes LEFT JOIN users ON recipes.user_id = users.id WHERE recipes.user_id = ? ORDER BY recipes.id DESC",
        (session["user"]["id"],),
    ).fetchall()
    saved = conn.execute(
        "SELECT recipes.*, users.name AS creator_name FROM favorites JOIN recipes ON favorites.recipe_id = recipes.id LEFT JOIN users ON recipes.user_id = users.id WHERE favorites.user_id = ? ORDER BY favorites.id DESC",
        (session["user"]["id"],),
    ).fetchall()
    conn.close()
    return render_template("profile.html", user_profile=user, created=created, saved=saved, user=session.get("user"))


@app.route("/my-recipes")
def my_recipes():
    if not session.get("user"):
        return redirect(url_for("login"))

    conn = get_db_connection()
    recipes_created = conn.execute(
        "SELECT recipes.*, users.name AS creator_name FROM recipes LEFT JOIN users ON recipes.user_id = users.id WHERE recipes.user_id = ? ORDER BY recipes.id DESC",
        (session["user"]["id"],),
    ).fetchall()
    conn.close()
    return render_template("my_recipes.html", recipes=recipes_created, user=session.get("user"))


@app.route("/share/<int:recipe_id>")
def share_recipe(recipe_id):
    return redirect(url_for("recipe_detail", recipe_id=recipe_id))


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
