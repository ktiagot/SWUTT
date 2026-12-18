import { runtimeValue } from './runtime-env';

// Production build. URLs come from assets/env.js at runtime (Docker env vars
// SOCKET_URL, CARD_IDENTIFIER_URL, CONTACT_EMAIL); by default the backend and
// the ml-service are expected on the same host as the page.
const sameHost = (port: number) =>
  typeof window === 'undefined' ? '' : `${window.location.protocol}//${window.location.hostname}:${port}`;

export const environment = {
    production: true,
    cardIdentifierActive: true,
    socketUrl: runtimeValue('socketUrl', sameHost(3001)),
    cardIdentifierUrl: runtimeValue('cardIdentifierUrl', sameHost(5050)),
    contactEmail: runtimeValue('contactEmail', ''),
    discordUrl: runtimeValue('discordUrl', ''),
    swuApiUrl: 'https://api.swudb.com/v1',
    gameType: 'StarWarsUnlimited',
    tcgPlayerAffiliateLink: 'https://www.tcgplayer.com'
};
