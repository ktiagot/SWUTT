"""
Integration tests against running services (backend + Redis, ml-service).

    SIGNALLER_URL       backend, default http://localhost:3001
    CARD_IDENTIFIER_URL ml-service, default http://localhost:5050

Socket tests use the real protocol of backend/src/app.ts:
  joinRoom (ack: user, room[, error]) -> newPeer to the others;
  gameEvent -> broadcast gameEvent with response; disconnect -> peerDisconnected.
Tests skip when a service is not reachable.
"""

import asyncio
import io
import os
import time
import uuid

import pytest
import requests
import socketio

SIGNALLER_URL = os.getenv("SIGNALLER_URL", "http://localhost:3001")
CARD_IDENTIFIER_URL = os.getenv("CARD_IDENTIFIER_URL", "http://localhost:5050")
TEST_TIMEOUT = 10  # seconds

# Enums from backend/src/domain/interfaces/IGame.ts (order matters)
GAME_TYPE_SWU = 1
USER_TYPE_PLAYER = 0
EVENT_MODIFY_PLAYER_PROPERTY = 1
EVENT_START_GAME = 2
EVENT_SHARE_CARD = 5
PROPERTY_LIFE_TOTAL = 0


def _service_up(url: str) -> bool:
    try:
        return requests.get(url, timeout=3).status_code < 500
    except requests.exceptions.RequestException:
        return False


requires_backend = pytest.mark.skipif(not _service_up(f"{SIGNALLER_URL}/"), reason="backend not running")
requires_ml = pytest.mark.skipif(not _service_up(f"{CARD_IDENTIFIER_URL}/health"), reason="ml-service not running")


def _join_payload(room_id, room_name, player_name):
    return {
        "playerId": None,
        "roomId": room_id,
        "roomName": room_name,
        "password": None,
        "gameType": GAME_TYPE_SWU,
        "playerName": player_name,
        "userType": USER_TYPE_PLAYER,
        "maxPlayers": 2,
        "reactionsEnabled": True,
        "isSharingImages": False,
        "isPublic": False,
        "joinerJwtToken": None,
        "allowSpectators": False,
    }


async def _join(client, room_id, room_name, player_name):
    """Join (or create, when room_id is unknown) a room; returns (user, room)."""
    result = await client.call("joinRoom", _join_payload(room_id, room_name, player_name), timeout=TEST_TIMEOUT)
    user, room, *error = result
    assert user and room, f"joinRoom failed: {error}"
    return user, room


async def _wait_for(client, event):
    """Future resolved with the payload of the next `event` received by client."""
    loop = asyncio.get_running_loop()
    fut = loop.create_future()

    def handler(data):
        if not fut.done():
            fut.set_result(data)

    client.on(event, handler)
    return fut


@pytest.fixture
async def two_players():
    """Two connected clients in the same new room; client 1 created it (admin)."""
    c1, c2 = socketio.AsyncClient(), socketio.AsyncClient()
    await c1.connect(SIGNALLER_URL)
    await c2.connect(SIGNALLER_URL)
    room_name = f"it_{int(time.time())}_{uuid.uuid4().hex[:6]}"
    user1, room = await _join(c1, str(uuid.uuid4()), room_name, "Player1")
    yield c1, c2, user1, room
    for c in (c1, c2):
        if c.connected:
            await c.disconnect()


@requires_backend
class TestRoomsAndSync:
    @pytest.mark.asyncio
    async def test_join_creates_room(self, two_players):
        _, _, user1, room = two_players
        assert room["id"] and room["name"].startswith("it_")
        assert user1["name"] == "Player1"
        assert user1.get("admin") is True  # first player of a room is its admin

    @pytest.mark.asyncio
    async def test_second_player_joins_same_room_and_peer_is_notified(self, two_players):
        c1, c2, _, room = two_players
        new_peer = await _wait_for(c1, "newPeer")
        user2, room2 = await _join(c2, room["id"], room["name"], "Player2")
        peer = await asyncio.wait_for(new_peer, TEST_TIMEOUT)
        assert room2["id"] == room["id"]
        assert peer["user"]["name"] == "Player2"
        assert {p["name"] for p in room2["players"]} == {"Player1", "Player2"}

    @pytest.mark.asyncio
    async def test_game_event_is_broadcast_to_the_other_player(self, two_players):
        c1, c2, user1, room = two_players
        await _join(c2, room["id"], room["name"], "Player2")

        started = await _wait_for(c2, "gameEvent")
        await c1.emit("gameEvent", {"event": EVENT_START_GAME})
        await asyncio.wait_for(started, TEST_TIMEOUT)

        changed = await _wait_for(c2, "gameEvent")
        await c1.emit("gameEvent", {
            "event": EVENT_MODIFY_PLAYER_PROPERTY,
            "payload": {"property": PROPERTY_LIFE_TOTAL, "amountToModify": 3},
        })
        event = await asyncio.wait_for(changed, TEST_TIMEOUT)
        assert event["event"] == EVENT_MODIFY_PLAYER_PROPERTY
        player1 = next(p for p in event["response"] if p["id"] == user1["id"])
        assert player1["lifeTotal"] == 3

    @pytest.mark.asyncio
    async def test_shared_card_reaches_other_player_with_sender(self, two_players):
        c1, c2, user1, room = two_players
        await _join(c2, room["id"], room["name"], "Player2")

        shared = await _wait_for(c2, "gameEvent")
        await c1.emit("gameEvent", {
            "event": EVENT_SHARE_CARD,
            "payload": {"id": "card-1", "name": "Leia Organa", "scannedSide": "front"},
        })
        event = await asyncio.wait_for(shared, TEST_TIMEOUT)
        assert event["event"] == EVENT_SHARE_CARD
        assert event["response"]["name"] == "Leia Organa"
        assert event["response"]["sharedBy"] == "Player1"
        assert event["response"]["sharedById"] == user1["id"]

    @pytest.mark.asyncio
    async def test_disconnect_notifies_remaining_player(self, two_players):
        c1, c2, _, room = two_players
        await _join(c2, room["id"], room["name"], "Player2")
        c2_sid = c2.get_sid()

        gone = await _wait_for(c1, "peerDisconnected")
        await c2.disconnect()
        payload = await asyncio.wait_for(gone, TEST_TIMEOUT)
        assert payload["socketId"] == c2_sid


@requires_ml
class TestCardIdentifier:
    def test_health(self):
        response = requests.get(f"{CARD_IDENTIFIER_URL}/health", timeout=5)
        assert response.status_code == 200
        assert response.json()["status"] == "ok"

    def test_detect_accepts_an_image(self):
        from PIL import Image

        buf = io.BytesIO()
        Image.new("RGB", (640, 480), color="black").save(buf, format="JPEG")
        buf.seek(0)
        response = requests.post(f"{CARD_IDENTIFIER_URL}/detect", files={"file": ("t.jpg", buf, "image/jpeg")}, timeout=10)
        assert response.status_code == 200
        assert response.json()["num_detected"] == 0

    def test_detect_rejects_invalid_image(self):
        response = requests.post(
            f"{CARD_IDENTIFIER_URL}/detect", files={"file": ("t.txt", b"not an image", "text/plain")}, timeout=10
        )
        assert response.status_code == 400
