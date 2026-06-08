"""Start the API server, load the DB, and add endpoints."""
import os
from flask import Flask, request, jsonify
from flask_migrate import Migrate
from flask_swagger import swagger
from flask_cors import CORS
from utils import APIException, generate_sitemap
from admin import setup_admin
from models import (
    Character,
    FavoriteCharacter,
    FavoritePlanet,
    Planet,
    User,
    db,
)

app = Flask(__name__)
app.url_map.strict_slashes = False

db_url = os.getenv("DATABASE_URL")
if db_url is not None:
    app.config['SQLALCHEMY_DATABASE_URI'] = db_url.replace(
        "postgres://",
        "postgresql://",
    )
else:
    app.config['SQLALCHEMY_DATABASE_URI'] = "sqlite:////tmp/test.db"
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

MIGRATE = Migrate(app, db)
db.init_app(app)
CORS(app)
setup_admin(app)

# Handle/serialize errors like a JSON object


@app.errorhandler(APIException)
def handle_invalid_usage(error):
    return jsonify(error.to_dict()), error.status_code

# generate sitemap with all your endpoints


@app.route('/')
def sitemap():
    return generate_sitemap(app)


@app.route('/user', methods=['GET'])
def handle_hello():

    response_body = {
        "msg": "Hello, this is your GET /user response "
    }

    return jsonify(response_body), 200


def get_json_body():
    return request.get_json(silent=True) or {}


def commit_and_serialize(record, status_code=200):
    db.session.add(record)
    db.session.commit()
    return jsonify(record.serialize()), status_code


def get_or_404(model, record_id, resource_name):
    record = db.session.get(model, record_id)
    if record is None:
        raise APIException(f"{resource_name} not found", status_code=404)
    return record


def delete_record(record):
    db.session.delete(record)
    db.session.commit()
    return "", 204


def require_fields(payload, fields):
    missing_fields = [field for field in fields if not payload.get(field)]
    if missing_fields:
        raise APIException(
            "Missing required fields",
            status_code=400,
            payload={"fields": missing_fields},
        )


@app.route('/users', methods=['GET'])
def get_users():
    users = User.query.order_by(User.id).all()
    return jsonify([user.serialize() for user in users]), 200


@app.route('/users/<int:user_id>', methods=['GET'])
def get_user(user_id):
    user = get_or_404(User, user_id, "User")
    return jsonify(user.serialize()), 200


@app.route('/users', methods=['POST'])
def create_user():
    payload = get_json_body()
    require_fields(payload, ["email", "password", "first_name", "last_name"])

    existing_user = User.query.filter_by(email=payload["email"]).first()
    if existing_user is not None:
        raise APIException("User email already exists", status_code=409)

    user = User(
        email=payload["email"],
        password=payload["password"],
        first_name=payload["first_name"],
        last_name=payload["last_name"],
        is_active=payload.get("is_active", True),
    )
    return commit_and_serialize(user, 201)


@app.route('/users/<int:user_id>', methods=['PUT'])
def update_user(user_id):
    user = get_or_404(User, user_id, "User")
    payload = get_json_body()

    if "email" in payload and payload["email"] != user.email:
        existing_user = User.query.filter_by(email=payload["email"]).first()
        if existing_user is not None:
            raise APIException("User email already exists", status_code=409)
        user.email = payload["email"]

    for field in ["password", "first_name", "last_name", "is_active"]:
        if field in payload:
            setattr(user, field, payload[field])

    db.session.commit()
    return jsonify(user.serialize()), 200


@app.route('/users/<int:user_id>', methods=['DELETE'])
def delete_user(user_id):
    user = get_or_404(User, user_id, "User")
    return delete_record(user)


@app.route('/planets', methods=['GET'])
def get_planets():
    planets = Planet.query.order_by(Planet.id).all()
    return jsonify([planet.serialize() for planet in planets]), 200


@app.route('/planets/<int:planet_id>', methods=['GET'])
def get_planet(planet_id):
    planet = get_or_404(Planet, planet_id, "Planet")
    return jsonify(planet.serialize()), 200


@app.route('/planets', methods=['POST'])
def create_planet():
    payload = get_json_body()
    require_fields(payload, ["name"])

    planet = Planet(
        name=payload["name"],
        climate=payload.get("climate"),
        terrain=payload.get("terrain"),
        population=payload.get("population"),
        diameter=payload.get("diameter"),
    )
    return commit_and_serialize(planet, 201)


@app.route('/planets/<int:planet_id>', methods=['PUT'])
def update_planet(planet_id):
    planet = get_or_404(Planet, planet_id, "Planet")
    payload = get_json_body()

    for field in ["name", "climate", "terrain", "population", "diameter"]:
        if field in payload:
            setattr(planet, field, payload[field])

    db.session.commit()
    return jsonify(planet.serialize()), 200


@app.route('/planets/<int:planet_id>', methods=['DELETE'])
def delete_planet(planet_id):
    planet = get_or_404(Planet, planet_id, "Planet")
    return delete_record(planet)


@app.route('/characters', methods=['GET'])
def get_characters():
    characters = Character.query.order_by(Character.id).all()
    return jsonify([character.serialize() for character in characters]), 200


@app.route('/characters/<int:character_id>', methods=['GET'])
def get_character(character_id):
    character = get_or_404(Character, character_id, "Character")
    return jsonify(character.serialize()), 200


@app.route('/characters', methods=['POST'])
def create_character():
    payload = get_json_body()
    require_fields(payload, ["name"])

    homeworld_id = payload.get("homeworld_id")
    if homeworld_id is not None:
        get_or_404(Planet, homeworld_id, "Homeworld")

    character = Character(
        name=payload["name"],
        gender=payload.get("gender"),
        birth_year=payload.get("birth_year"),
        height=payload.get("height"),
        mass=payload.get("mass"),
        homeworld_id=homeworld_id,
    )
    return commit_and_serialize(character, 201)


@app.route('/characters/<int:character_id>', methods=['PUT'])
def update_character(character_id):
    character = get_or_404(Character, character_id, "Character")
    payload = get_json_body()

    if "homeworld_id" in payload and payload["homeworld_id"] is not None:
        get_or_404(Planet, payload["homeworld_id"], "Homeworld")

    character_fields = [
        "name",
        "gender",
        "birth_year",
        "height",
        "mass",
        "homeworld_id",
    ]
    for field in character_fields:
        if field in payload:
            setattr(character, field, payload[field])

    db.session.commit()
    return jsonify(character.serialize()), 200


@app.route('/characters/<int:character_id>', methods=['DELETE'])
def delete_character(character_id):
    character = get_or_404(Character, character_id, "Character")
    return delete_record(character)


@app.route('/users/<int:user_id>/favorites/planets', methods=['GET'])
def get_user_favorite_planets(user_id):
    get_or_404(User, user_id, "User")
    favorites = FavoritePlanet.query.filter_by(user_id=user_id).order_by(
        FavoritePlanet.id
    ).all()
    return jsonify([favorite.serialize() for favorite in favorites]), 200


@app.route('/favorites/planets/<int:planet_id>', methods=['POST'])
def create_favorite_planet(planet_id):
    payload = get_json_body()
    user_id = payload.get("user_id")
    if user_id is None:
        raise APIException(
            "Missing required fields",
            status_code=400,
            payload={"fields": ["user_id"]},
        )

    get_or_404(User, user_id, "User")
    get_or_404(Planet, planet_id, "Planet")

    existing_favorite = FavoritePlanet.query.filter_by(
        user_id=user_id,
        planet_id=planet_id,
    ).first()
    if existing_favorite is not None:
        raise APIException("Favorite planet already exists", status_code=409)

    favorite = FavoritePlanet(user_id=user_id, planet_id=planet_id)
    return commit_and_serialize(favorite, 201)


@app.route('/favorites/planets/<int:favorite_id>', methods=['DELETE'])
def delete_favorite_planet(favorite_id):
    favorite = get_or_404(FavoritePlanet, favorite_id, "Favorite planet")
    return delete_record(favorite)


@app.route('/users/<int:user_id>/favorites/characters', methods=['GET'])
def get_user_favorite_characters(user_id):
    get_or_404(User, user_id, "User")
    favorites = FavoriteCharacter.query.filter_by(user_id=user_id).order_by(
        FavoriteCharacter.id
    ).all()
    return jsonify([favorite.serialize() for favorite in favorites]), 200


@app.route('/favorites/characters/<int:character_id>', methods=['POST'])
def create_favorite_character(character_id):
    payload = get_json_body()
    user_id = payload.get("user_id")
    if user_id is None:
        raise APIException(
            "Missing required fields",
            status_code=400,
            payload={"fields": ["user_id"]},
        )

    get_or_404(User, user_id, "User")
    get_or_404(Character, character_id, "Character")

    existing_favorite = FavoriteCharacter.query.filter_by(
        user_id=user_id,
        character_id=character_id,
    ).first()
    if existing_favorite is not None:
        raise APIException(
            "Favorite character already exists",
            status_code=409,
        )

    favorite = FavoriteCharacter(user_id=user_id, character_id=character_id)
    return commit_and_serialize(favorite, 201)


@app.route('/favorites/characters/<int:favorite_id>', methods=['DELETE'])
def delete_favorite_character(favorite_id):
    favorite = get_or_404(FavoriteCharacter, favorite_id, "Favorite character")
    return delete_record(favorite)

# this only runs if `$ python src/app.py` is executed


if __name__ == '__main__':
    PORT = int(os.environ.get('PORT', 3000))
    app.run(host='0.0.0.0', port=PORT, debug=False)
