import os
import sys
import unittest


ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC_DIR = os.path.join(ROOT_DIR, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from app import app  # noqa: E402
from models import (  # noqa: E402
    Character,
    FavoriteCharacter,
    FavoritePlanet,
    Planet,
    User,
    db,
)


class StarWarsAPITestCase(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        self.client = app.test_client()
        with app.app_context():
            db.drop_all()
            db.create_all()

            user = User(
                email="luke@example.com",
                password="secret",
                first_name="Luke",
                last_name="Skywalker",
            )
            tatooine = Planet(
                name="Tatooine",
                climate="arid",
                terrain="desert",
                population="200000",
                diameter="10465",
            )
            leia = Character(
                name="Leia Organa",
                gender="female",
                birth_year="19BBY",
                height="150",
                mass="49",
            )
            db.session.add_all([user, tatooine, leia])
            db.session.commit()
            leia.homeworld_id = tatooine.id
            db.session.commit()

            self.user_id = user.id
            self.planet_id = tatooine.id
            self.character_id = leia.id

    def tearDown(self):
        with app.app_context():
            db.session.remove()
            db.drop_all()

    def test_users_can_be_listed_and_created(self):
        list_response = self.client.get("/users")

        self.assertEqual(list_response.status_code, 200)
        self.assertEqual(
            list_response.get_json()[0]["email"],
            "luke@example.com",
        )

        create_response = self.client.post(
            "/users",
            json={
                "email": "han@example.com",
                "password": "falcon",
                "first_name": "Han",
                "last_name": "Solo",
            },
        )

        self.assertEqual(create_response.status_code, 201)
        self.assertEqual(
            create_response.get_json()["email"],
            "han@example.com",
        )

    def test_planets_can_be_listed_created_and_fetched(self):
        create_response = self.client.post(
            "/planets",
            json={
                "name": "Alderaan",
                "climate": "temperate",
                "terrain": "grasslands",
                "population": "2000000000",
                "diameter": "12500",
            },
        )

        self.assertEqual(create_response.status_code, 201)
        planet_id = create_response.get_json()["id"]

        get_response = self.client.get(f"/planets/{planet_id}")
        list_response = self.client.get("/planets")

        self.assertEqual(get_response.status_code, 200)
        self.assertEqual(get_response.get_json()["name"], "Alderaan")
        self.assertGreaterEqual(len(list_response.get_json()), 2)

    def test_characters_can_be_listed_created_and_fetched(self):
        create_response = self.client.post(
            "/characters",
            json={
                "name": "Darth Vader",
                "gender": "male",
                "birth_year": "41.9BBY",
                "height": "202",
                "mass": "136",
                "homeworld_id": self.planet_id,
            },
        )

        self.assertEqual(create_response.status_code, 201)
        character_id = create_response.get_json()["id"]

        get_response = self.client.get(f"/characters/{character_id}")
        list_response = self.client.get("/characters")

        self.assertEqual(get_response.status_code, 200)
        self.assertEqual(
            get_response.get_json()["homeworld_id"],
            self.planet_id,
        )
        self.assertGreaterEqual(len(list_response.get_json()), 2)

    def test_favorite_planets_can_be_created_listed_and_deleted(self):
        create_response = self.client.post(
            f"/favorites/planets/{self.planet_id}",
            json={"user_id": self.user_id},
        )

        self.assertEqual(create_response.status_code, 201)
        favorite_id = create_response.get_json()["id"]

        list_response = self.client.get(
            f"/users/{self.user_id}/favorites/planets"
        )
        delete_response = self.client.delete(
            f"/favorites/planets/{favorite_id}"
        )

        self.assertEqual(len(list_response.get_json()), 1)
        self.assertEqual(delete_response.status_code, 204)
        with app.app_context():
            self.assertIsNone(db.session.get(FavoritePlanet, favorite_id))

    def test_favorite_characters_can_be_created_listed_and_deleted(self):
        create_response = self.client.post(
            f"/favorites/characters/{self.character_id}",
            json={"user_id": self.user_id},
        )

        self.assertEqual(create_response.status_code, 201)
        favorite_id = create_response.get_json()["id"]

        list_response = self.client.get(
            f"/users/{self.user_id}/favorites/characters"
        )
        delete_response = self.client.delete(
            f"/favorites/characters/{favorite_id}"
        )

        self.assertEqual(len(list_response.get_json()), 1)
        self.assertEqual(delete_response.status_code, 204)
        with app.app_context():
            self.assertIsNone(db.session.get(FavoriteCharacter, favorite_id))

    def test_duplicate_favorite_planet_returns_conflict(self):
        self.client.post(
            f"/favorites/planets/{self.planet_id}",
            json={"user_id": self.user_id},
        )

        duplicate_response = self.client.post(
            f"/favorites/planets/{self.planet_id}",
            json={"user_id": self.user_id},
        )

        self.assertEqual(duplicate_response.status_code, 409)

    def test_missing_records_return_not_found(self):
        planet_response = self.client.get("/planets/999")
        character_response = self.client.post(
            "/characters",
            json={"name": "Unknown", "homeworld_id": 999},
        )

        self.assertEqual(planet_response.status_code, 404)
        self.assertEqual(character_response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
