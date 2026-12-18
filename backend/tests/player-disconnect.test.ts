/**
 * Property-Based Test: Player Disconnect Notification
 * Feature: star-wars-unlimited-integration
 * Property 10: Player Disconnect Notification
 * Validates: Requirements 6.4
 * 
 * For any player disconnect event in a room with other connected players, 
 * all remaining players should receive a disconnect notification message 
 * containing the disconnected player's ID.
 */

import 'reflect-metadata';
import * as fc from 'fast-check';
import { Room } from '../src/domain/rooms/room';
import { GameType } from '../src/domain/interfaces/IGame';
import { Player } from '../src/domain/users/player';
import { IRoomHistoryEvent, RoomEvent } from '../src/domain/interfaces/IRoom';

describe('Property 10: Player Disconnect Notification', () => {
  
  test('userDisconnected creates history event with player info', () => {
    fc.assert(
      fc.property(
        fc.integer({ min: 2, max: 6 }), // number of players
        fc.integer({ min: 0, max: 5 }), // index of player to disconnect
        fc.string({ minLength: 3, maxLength: 20 }), // player name prefix
        (numPlayers, disconnectIndex, namePrefix) => {
          // Ensure disconnect index is valid
          const validDisconnectIndex = disconnectIndex % numPlayers;
          
          // Create room with SWU game
          const room = new Room('Test Room', '', GameType.StarWarsUnlimited, numPlayers);
          
          // Add players
          const players: Player[] = [];
          for (let i = 0; i < numPlayers; i++) {
            const player = new Player(`${namePrefix}${i}`, `socket${i}`, i, 30);
            room.players.push(player);
            room.playerSockets.push(`socket${i}`);
            players.push(player);
          }

          const disconnectingPlayer = players[validDisconnectIndex];
          const initialPlayerCount = room.players.length;

          // Simulate player disconnect
          const historyEvent: IRoomHistoryEvent | undefined = room.userDisconnected(
            disconnectingPlayer.socketId,
            disconnectingPlayer.id
          );

          // Assertions
          expect(historyEvent).toBeDefined();
          expect(historyEvent?.type).toBe(RoomEvent[RoomEvent.PlayerRemoved]);
          expect(historyEvent?.value).toBeDefined();
          expect(historyEvent?.value.id).toBe(disconnectingPlayer.id);
          expect(historyEvent?.value.name).toBe(disconnectingPlayer.name);
          
          // Verify player was removed from room
          expect(room.players.length).toBe(initialPlayerCount - 1);
          expect(room.players.find(p => p.id === disconnectingPlayer.id)).toBeUndefined();
          
          // Verify socket was removed
          expect(room.playerSockets).not.toContain(disconnectingPlayer.socketId);

          return true;
        }
      ),
      { numRuns: 100 }
    );
  });

  test('userDisconnected handles last player correctly', () => {
    fc.assert(
      fc.property(
        fc.string({ minLength: 3, maxLength: 20 }), // player name
        (playerName) => {
          // Create room with single player
          const room = new Room('Test Room', '', GameType.StarWarsUnlimited, 4);
          
          const player = new Player(playerName, 'socket1', 0, 30);
          room.players.push(player);
          room.playerSockets.push('socket1');

          // Simulate player disconnect
          const historyEvent: IRoomHistoryEvent | undefined = room.userDisconnected(
            player.socketId,
            player.id
          );

          // Assertions
          expect(historyEvent).toBeDefined();
          expect(historyEvent?.value.id).toBe(player.id);
          expect(historyEvent?.value.name).toBe(playerName);
          
          // Verify room is now empty
          expect(room.players.length).toBe(0);
          expect(room.playerSockets.length).toBe(0);

          return true;
        }
      ),
      { numRuns: 100 }
    );
  });

  test('userDisconnected without playerId only removes socket', () => {
    fc.assert(
      fc.property(
        fc.integer({ min: 2, max: 6 }), // number of players
        fc.integer({ min: 0, max: 5 }), // index of player to disconnect
        (numPlayers, disconnectIndex) => {
          const validDisconnectIndex = disconnectIndex % numPlayers;
          
          // Create room
          const room = new Room('Test Room', '', GameType.StarWarsUnlimited, numPlayers);
          
          // Add players
          for (let i = 0; i < numPlayers; i++) {
            const player = new Player(`Player${i}`, `socket${i}`, i, 30);
            room.players.push(player);
            room.playerSockets.push(`socket${i}`);
          }

          const disconnectingPlayer = room.players[validDisconnectIndex];
          const initialPlayerCount = room.players.length;

          // Simulate disconnect without playerId (spectator or temporary disconnect)
          const historyEvent: IRoomHistoryEvent | undefined = room.userDisconnected(
            disconnectingPlayer.socketId,
            null
          );

          // Assertions
          // Socket should be removed
          expect(room.playerSockets).not.toContain(disconnectingPlayer.socketId);
          
          // Player count should remain the same (player not removed, just socket)
          expect(room.players.length).toBe(initialPlayerCount);

          return true;
        }
      ),
      { numRuns: 100 }
    );
  });

  test('userDisconnected handles spectator disconnect', () => {
    fc.assert(
      fc.property(
        fc.integer({ min: 1, max: 4 }), // number of spectators
        fc.integer({ min: 0, max: 3 }), // index of spectator to disconnect
        (numSpectators, disconnectIndex) => {
          const validDisconnectIndex = disconnectIndex % numSpectators;
          
          // Create room
          const room = new Room('Test Room', '', GameType.StarWarsUnlimited, 4);
          
          // Add spectators
          for (let i = 0; i < numSpectators; i++) {
            room.spectatorSockets.push(`spectator_socket${i}`);
          }

          const disconnectingSocket = room.spectatorSockets[validDisconnectIndex];
          const initialSpectatorCount = room.spectatorSockets.length;

          // Simulate spectator disconnect
          const historyEvent: IRoomHistoryEvent | undefined = room.userDisconnected(
            disconnectingSocket,
            null
          );

          // Assertions
          // Spectator socket should be removed
          expect(room.spectatorSockets).not.toContain(disconnectingSocket);
          expect(room.spectatorSockets.length).toBe(initialSpectatorCount - 1);

          return true;
        }
      ),
      { numRuns: 100 }
    );
  });

  test('multiple sequential disconnects maintain correct state', () => {
    fc.assert(
      fc.property(
        fc.integer({ min: 3, max: 6 }), // number of players
        fc.array(fc.integer({ min: 0, max: 5 }), { minLength: 1, maxLength: 3 }), // players to disconnect
        (numPlayers, disconnectIndices) => {
          // Create room
          const room = new Room('Test Room', '', GameType.StarWarsUnlimited, numPlayers);
          
          // Add players
          const players: Player[] = [];
          for (let i = 0; i < numPlayers; i++) {
            const player = new Player(`Player${i}`, `socket${i}`, i, 30);
            room.players.push(player);
            room.playerSockets.push(`socket${i}`);
            players.push(player);
          }

          const disconnectedPlayers: Player[] = [];
          let expectedPlayerCount = numPlayers;

          // Disconnect players sequentially
          for (const index of disconnectIndices) {
            const validIndex = index % room.players.length;
            if (room.players.length === 0) break;
            
            const playerToDisconnect = room.players[validIndex];
            disconnectedPlayers.push(playerToDisconnect);
            
            const historyEvent = room.userDisconnected(
              playerToDisconnect.socketId,
              playerToDisconnect.id
            );

            expectedPlayerCount--;

            // Verify event was created
            expect(historyEvent).toBeDefined();
            expect(historyEvent?.value.id).toBe(playerToDisconnect.id);
            
            // Verify player count decreased
            expect(room.players.length).toBe(expectedPlayerCount);
          }

          // Verify all disconnected players are gone
          disconnectedPlayers.forEach(disconnectedPlayer => {
            expect(room.players.find(p => p.id === disconnectedPlayer.id)).toBeUndefined();
            expect(room.playerSockets).not.toContain(disconnectedPlayer.socketId);
          });

          return true;
        }
      ),
      { numRuns: 100 }
    );
  });

  test('disconnect event is logged in room history', () => {
    fc.assert(
      fc.property(
        fc.integer({ min: 2, max: 4 }), // number of players
        fc.string({ minLength: 3, maxLength: 20 }), // player name
        (numPlayers, playerName) => {
          // Create room
          const room = new Room('Test Room', '', GameType.StarWarsUnlimited, numPlayers);
          
          // Add players
          for (let i = 0; i < numPlayers; i++) {
            const player = new Player(i === 0 ? playerName : `Player${i}`, `socket${i}`, i, 30);
            room.players.push(player);
            room.playerSockets.push(`socket${i}`);
          }

          const initialHistoryLength = room.history.length;
          const disconnectingPlayer = room.players[0];

          // Simulate disconnect
          room.userDisconnected(disconnectingPlayer.socketId, disconnectingPlayer.id);

          // Verify history was updated
          expect(room.history.length).toBe(initialHistoryLength + 1);
          
          const lastHistoryEvent = room.history[room.history.length - 1];
          expect(lastHistoryEvent.type).toBe(RoomEvent[RoomEvent.PlayerRemoved]);
          expect(lastHistoryEvent.value.name).toBe(playerName);
          expect(lastHistoryEvent.createdAt).toBeDefined();

          return true;
        }
      ),
      { numRuns: 100 }
    );
  });
});
