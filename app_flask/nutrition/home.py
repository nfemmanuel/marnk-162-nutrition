from flask import Blueprint, render_template


home_bp = Blueprint("home", __name__)


@home_bp.route("/")
def index():
    return render_template("home.html")


@home_bp.get("/privacy")
def privacy():
    """Let visitors read the privacy policy before creating an account."""
    return render_template("privacy.html")
