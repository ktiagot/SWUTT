import { runtimeValue } from './runtime-env';

// Local development (ng serve): backend on :3001, ml-service on :5050.
export const environment = {
    production: false,
    cardIdentifierActive: true,
    socketUrl: runtimeValue('socketUrl', 'http://localhost:3001'),
    cardIdentifierUrl: runtimeValue('cardIdentifierUrl', 'http://localhost:5050'),
    contactEmail: runtimeValue('contactEmail', ''),
    discordUrl: runtimeValue('discordUrl', ''),
    swuApiUrl: 'https://api.swudb.com/v1',
    gameType: 'StarWarsUnlimited',
    tcgPlayerAffiliateLink: '' // Not used for SWU
};
