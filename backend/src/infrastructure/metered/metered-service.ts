import axios from 'axios';
import { logger } from '../logger';

const backupIceServers = [
  { urls: 'stun:stun.l.google.com:19302' },
  { urls: 'stun:stun1.l.google.com:19302' },
  { urls: 'stun:stun2.l.google.com:19302' },
  { urls: 'stun:stun3.l.google.com:19302' },
  { urls: 'stun:stun4.l.google.com:19302' },
  { urls: 'stun:stun.stunprotocol.org:3478' },
  { urls: 'stun:stun.ekiga.net' },
  { urls: 'stun:stun.ideasip.com' },
  { urls: 'stun:stun.voiparound.com' },
  { urls: 'stun:stun.voipbuster.com' },
  { urls: 'stun:stun.voipstunt.com' },
  { urls: 'stun:stun.counterpath.net' },
  { urls: 'stun:stun.sipgate.net:10000' },
];

/**
 * ICE servers for WebRTC: public STUN servers, plus TURN credentials from
 * Metered (https://www.metered.ca) when METERED_DOMAIN (e.g. "myapp.metered.live")
 * and METERED_API_KEY are set. TURN is only needed when players are behind
 * restrictive NATs; without it, STUN-only is used.
 */
export const getIceServerList = async (): Promise<any[]> => {
  const domain = process.env.METERED_DOMAIN;
  const secret = process.env.METERED_API_KEY;
  if (!domain || !secret) {
    return backupIceServers;
  }

  try {
    const authResponse = await axios.post(
      `https://${domain}/api/v1/turn/credential?secretKey=${encodeURIComponent(secret)}`,
      { expiryInSeconds: 14400 },
      { headers: { 'Content-Type': 'application/json' }, timeout: 8000 },
    );

    const serverResponse = await axios.get(
      `https://${domain}/api/v1/turn/credentials?apiKey=${encodeURIComponent(authResponse.data.apiKey)}`,
      { timeout: 8000 },
    );

    if (serverResponse?.data) {
      return backupIceServers.concat(serverResponse.data);
    }
  } catch (error) {
    logger.error('Error getting metered ICE servers: ', error);
  }

  return backupIceServers;
};
