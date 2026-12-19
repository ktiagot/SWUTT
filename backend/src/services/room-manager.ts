import { GameError, GameErrorSeverity, GameErrorType } from '../domain/interfaces/IGame';
import { plainToInstance } from 'class-transformer';
import { lockRoomAndGetState, getRoomUnsafe, deleteRoomAndUnlock } from '../infrastructure/redis/redis';
import { ICreateRoomParams } from '../domain/interfaces/ICreateRoomParams';
import { addRoom, deleteRoom } from '../infrastructure/mongo/mongo-repository';
import { Room } from '../domain/rooms/room';
import { RegExpMatcher, englishDataset, englishRecommendedTransformers } from 'obscenity';
import { logger } from '../infrastructure/logger';

//getOrCreateRoom can move all the if statements to the Room obj
//update redis.ts so it returns a Room or null, not a string + a lock
//move parseroom to redis.ts

/** Formats a room can be created with (anything else keeps the default, premier). */
const ROOM_FORMATS = ['premier', 'eternal', 'twinsuns'];

class RoomManager {
  async getOrCreateRoom(params: ICreateRoomParams): Promise<Room> {
    const redisResult = await lockRoomAndGetState(params.roomId);
    let room: Room;
    if (!redisResult.room) {
      if (!params.roomName) {
        throw new GameError(GameErrorType.GameNotStarted, 'Room name required', GameErrorSeverity.Error);
      }

      // Public rooms are listed for everyone; no account needed, but the name is filtered.
      if (params.public) {
        if (!this.validRoomName(params.roomName)) {
          throw new GameError(GameErrorType.InvalidAction, 'Inappropriate Room Name', GameErrorSeverity.Error);
        }
      }

      //create new room
      room = new Room(params.roomName, params.password, params.gameType, params.maxPlayers);
      //manually assign these as they arent common
      if (params.scheduledRoom) {
        room.scheduledRoom = params.scheduledRoom;
      }
      if (params.initialScheduleTTLInSeconds > 0) {
        room.initialScheduleTTLInSeconds = params.initialScheduleTTLInSeconds;
      }
      //auto create password if the room is private and no password was given
      if (params.private && !params.password) {
        room.password = room.generateRandomPassword(10);
      }
      if (params.reactionsEnabled == false) {
        room.reactionsEnabled = false;
      }
      if (params.allowPlayerKicking == false) {
        room.allowPlayerKicking = false;
      }
      if (params.public != undefined && params.public != null) {
        room.public = params.public;
      }
      if (params.format && ROOM_FORMATS.includes(params.format)) {
        room.format = params.format;
      }
      // Spectators are the creator's choice, for public and private rooms alike.
      if (params.allowSpectators != undefined && params.allowSpectators != null) {
        room.allowSpectators = params.allowSpectators;
      }

      //track in mongo
      await addRoom(room);
    } else {
      room = this.parseRoom(redisResult.room);
    }

    room.redisLock = redisResult.lock;

    return room;
  }

  async getRoom(roomId: string): Promise<Room> {
    const redisResult = await lockRoomAndGetState(roomId);
    const rawRoom = redisResult.room;
    if (!rawRoom) {
      return null;
    }

    const room: Room = this.parseRoom(rawRoom);
    room.redisLock = redisResult.lock;

    return room;
  }

  async getRoomUnsafe(roomId: string): Promise<Room> {
    const redisResult = await getRoomUnsafe(roomId);
    const rawRoom = redisResult.room;
    if (!rawRoom) {
      return null;
    }

    const room: Room = this.parseRoom(rawRoom);
    return room;
  }

  parseRoom(roomString: string): Room {
    const rawJSON = JSON.parse(roomString);

    const game = Room.createGame(rawJSON.game.gameType);

    Object.assign(game, rawJSON.game);
    game.hydrate();
    const room: Room = plainToInstance(Room, JSON.parse(roomString));
    room.game = game;

    return room;
  }

  async deleteRoom(room: Room) {
    try {
      await deleteRoomAndUnlock(room);
    } catch (error) {
      logger.info('catching delete room: ', error);
    }

    await deleteRoom(room);
  }

  validRoomName = (name: string): boolean => {
    const matcher = new RegExpMatcher({
      ...englishDataset.build(),
      ...englishRecommendedTransformers,
    });
    if (matcher.getAllMatches(name).length > 0) {
      return false;
    }
    return true;
  };
}

export default new RoomManager();
