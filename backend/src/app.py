from flask import Flask
from flask_cors import CORS
from config import Config
from routes.search import search_bp

def create_app():
    app = Flask(__name__)
    CORS(app)

    app.register_blueprint(search_bp)

    return app

app = create_app()

if __name__ == '__main__':
    app.run(debug=Config.API_DEBUG, host=Config.API_HOST, port=8000)
