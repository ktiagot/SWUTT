/**
 * The backend sends game errors as English text. Map the known ones to
 * translation keys ("serverErrors.*"); unknown messages are shown as sent.
 */
const EXACT: Record<string, string> = {
  'The game has not started yet. Please start the game.': 'gameNotStarted',
  'Only admins can change player order!': 'onlyAdminsTurnOrder',
  'Card shared recently': 'cardSharedRecently',
  'Reactions are not enabled for this game': 'reactionsDisabled',
  'You have been banned from this room.': 'banned',
  'Invalid Password': 'invalidPassword',
  'No spectators allowed': 'noSpectators',
  'You cant make that action': 'notAllowed',
  'Player not found': 'playerNotFound',
  'Calling player is not admin': 'notAdmin',
  'Could not find player': 'playerNotFound',
  'Room name required': 'roomNameRequired',
  'Inappropriate Room Name': 'inappropriateRoomName',
};

export function serverErrorKey(message: string): { key: string; params?: Record<string, string> } {
  const exact = EXACT[message?.trim()];
  if (exact) {
    return { key: `serverErrors.${exact}` };
  }
  const wait = /^You must wait (\d+) seconds before another reaction$/.exec(message?.trim() ?? '');
  if (wait) {
    return { key: 'serverErrors.reactionCooldown', params: { seconds: wait[1] } };
  }
  return { key: message };
}
