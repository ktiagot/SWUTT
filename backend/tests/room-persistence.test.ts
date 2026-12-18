/**
 * Rooms are saved to Redis as JSON and rebuilt by RoomManager.parseRoom.
 * Regression: SWUGame Maps became {} after the first save, so the second
 * player to join failed with "this.initiatives.set is not a function".
 */
import 'reflect-metadata';
import { Room } from '../src/domain/rooms/room';
import { GameType } from '../src/domain/interfaces/IGame';
import { SWUGame } from '../src/domain/games/swu-game';
import RoomManager from '../src/services/room-manager';
import { Player } from '../src/domain/users/player';

function roundTrip(room: Room): Room {
  return RoomManager.parseRoom(JSON.stringify(room));
}

describe('Room persistence (JSON round trip)', () => {
  it('keeps SWU state and Map behaviour after save/load', () => {
    const room = new Room('table', null, GameType.StarWarsUnlimited, 2);
    const game = room.game as SWUGame;
    const p1 = new Player('Leia', 'socket-1', 0, 0);
    game.setPlayerDefaults(p1, room);
    game.leaders.set(p1.id, { id: 'leader-1', name: 'Leia Organa' } as never);
    game.initiatives.set(p1.id, true);

    const loaded = roundTrip(room);
    const loadedGame = loaded.game as SWUGame;

    expect(loadedGame).toBeInstanceOf(SWUGame);
    expect(loadedGame.leaders.get(p1.id)?.name).toBe('Leia Organa');
    expect(loadedGame.initiatives.get(p1.id)).toBe(true);

    // The second player joining a loaded room used to throw here.
    const p2 = new Player('Han', 'socket-2', 1, 0);
    expect(() => loadedGame.setPlayerDefaults(p2, loaded)).not.toThrow();
    expect(loadedGame.initiatives.get(p2.id)).toBe(false);
  });

  it('survives several save/load cycles', () => {
    let room = new Room('table', null, GameType.StarWarsUnlimited, 2);
    const p1 = new Player('Leia', 'socket-1', 0, 0);
    (room.game as SWUGame).bases.set(p1.id, { id: 'base-1', name: 'Echo Base' } as never);
    for (let i = 0; i < 3; i++) {
      room = roundTrip(room);
    }
    expect((room.game as SWUGame).bases.get(p1.id)?.name).toBe('Echo Base');
  });
});
