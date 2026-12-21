/**
 * The backend sends game errors as English text. Map the known ones to
 * translation keys ("serverErrors.*"); unknown messages are shown as sent.
 */
const EXACT: Record<string, string> = {
  'The game has not started yet. Please start the game.': 'gameNotStarted',
  'Only admins can change player order!': 'onlyAdminsTurnOrder',
  'Card shared recently': 'cardSharedRecently',
  'You have been banned from this room.': 'banned',
  'Invalid Password': 'invalidPassword',
  'No spectators allowed': 'noSpectators',
  'You cant make that action': 'notAllowed',
  'Player not found': 'playerNotFound',
  'Calling player is not admin': 'notAdmin',
  'Could not find player': 'playerNotFound',
  'Room name required': 'roomNameRequired',
  'Inappropriate Room Name': 'inappropriateRoomName',
  'That counter is not used in this format': 'counterNotInFormat',
  'Only Twin Suns has a second leader': 'secondLeaderTwinSuns',
  'The first player was already drawn': 'firstPlayerDrawn',
  'The game has already started': 'gameAlreadyStarted',
  'At least 2 players are needed to start': 'needPlayers',
  'Only the drawn player can choose who starts': 'onlyDrawnChooses',
};

export function serverErrorKey(message: string): { key: string; params?: Record<string, string> } {
  const exact = EXACT[message?.trim()];
  if (exact) {
    return { key: `serverErrors.${exact}` };
  }
  return { key: message };
}
