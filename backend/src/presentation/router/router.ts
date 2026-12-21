const express = require('express');
const router = express.Router();

import { isRoomPasswordProtected } from '../../infrastructure/redis/redis';
import axios from 'axios';
import { createRoom } from '../../domain/rooms/room-controller';
import { Room } from '../../domain/rooms/room';
import { redisClient } from '../../infrastructure/redis/redis';
import { logMessage } from '../../infrastructure/mongo/services/log-service';
import { checkBearerToken } from './bearer-token-check';
import { getAdminAnalytic, getHomeAnalytic } from '../../services/analytics-service';
import { getIceServerList } from '../../infrastructure/metered/metered-service';
import { logger } from '../../infrastructure/logger';

router.get('/', (req: any, res: any) => {
  res.status(200).send('Beating...');
});

router.post('/log', async (req: any, res: any) => {
  try {
    const newLog = await logMessage(req.body);
    res.status(201).json(newLog);
  } catch (error) {
    logger.error('Error logging: ', error);
    res.status(500).json({ message: 'Failed to log' });
  }
});

/**
 * @swagger
 * /analytics:
 *   get:
 *     summary: Get dashboard analytics
 */
router.get('/analytics', checkBearerToken, async (req: any, res: any) => {
  try {
    const analytic = await getAdminAnalytic();
    res.json(analytic);
  } catch (error) {
    logger.error('Error fetching analytics data:', error);
    res.status(500).json({ message: 'Internal server error' });
  }
});

/**
 * @swagger
 * /homeAnalytic:
 *   get:
 *     summary: Get home analytic
 */

router.get('/homeAnalytic', async (req: any, res: any) => {
  try {
    const analytic = await getHomeAnalytic();
    res.json(analytic);
  } catch (error) {
    logger.error('Error fetching analytics data:', error);
    res.status(500).json({ message: 'Internal server error' });
  }
});

router.get('/news', async (req: any, res: any) => {
  try {
    const news = await redisClient.get('globalNews');
    res.status(200).json(JSON.parse(news));
  } catch (error) {
    logger.info('Error fetching news: ', error);
    res.status(500).json({ message: 'Failed to get news' });
  }
});

// Opens a GitHub issue from the in-app "report a problem" form.
// Needs REPORT_GITHUB_REPO ("owner/repo") and REPORT_GITHUB_CODE (token with issues:write).
router.post('/report-issue', async (req: any, res: any) => {
  const { title, body, email } = req.body;
  const repo = process.env.REPORT_GITHUB_REPO;
  if (!repo || !process.env.REPORT_GITHUB_CODE) {
    return res.status(503).json({ message: 'Issue reporting is not configured' });
  }
  try {
    const response = await axios.post(
      `https://api.github.com/repos/${repo}/issues`,
      {
        title: title,
        body: 'User Email: ' + email + '\n' + body,
        labels: ['user_submitted_issues'],
      },
      {
        headers: {
          Authorization: `token ${process.env.REPORT_GITHUB_CODE}`,
          'Content-Type': 'application/json',
        },
      },
    );

    res.status(200).json({ message: 'Issue created successfully!', data: response.data });
  } catch (error) {
    logger.error('Error creating issue:', error);
    res.status(500).json({ message: 'Failed to create issue', error: error?.response?.data });
  }
});

// Search SWU cards by name — proxies to swuapi.com
router.get('/swu-cards', async (req: any, res: any) => {
  const name = req.query.name;
  if (!name || name.length < 2) {
    return res.json([]);
  }
  // Optional card type (leader/base pickers); anything else is ignored
  const type = ['Leader', 'Base'].includes(req.query.type) ? req.query.type : '';
  try {
    // 50 printings: the frontend keeps one per card, so 20 hid distinct cards behind Foil/Hyperspace copies
    const query = `name=${encodeURIComponent(name)}&limit=50${type ? `&type=${type}` : ''}`;
    const response = await axios.get(`https://www.swuapi.com/cards?${query}`, {
      timeout: 8000,
    });
    const data = response.data;
    const cards = data.cards || data.data || (Array.isArray(data) ? data : []);

    const normalized = cards.map((card: any) => {
      const frontUrl = card.front_image_url || '';
      return {
        id: card.uuid || card.id,
        name: card.name || 'Unknown',
        subtitle: card.subtitle || '',
        set: card.set_code || card.set || '',
        set_name: card.set_code || '',
        collector_number: card.collector_number || card.card_number || '',
        type: card.type || '',
        aspects: card.aspects || [],
        cost: card.cost ?? 0,
        power: card.power,
        hp: card.hp,
        rarity: card.rarity || '',
        text: card.text || card.front_text || '',
        traits: card.traits || [],
        keywords: card.keywords || [],
        arena: card.arena || '',
        variant: card.variant_type || '',
        image_uris: {
          small: frontUrl,
          normal: frontUrl,
          large: frontUrl,
        },
        frontImageUrl: frontUrl,
        backImageUrl: card.back_image_url || '',
      };
    });
    res.json(normalized);
  } catch (error: any) {
    logger.error('Error searching SWU cards:', error.message);
    res.status(502).json({ message: 'Failed to search cards' });
  }
});

// Fetch SWU card by UUID — proxies to swuapi.com
router.get('/swu-cards/:id', async (req: any, res: any) => {
  const cardId = req.params.id;
  try {
    const response = await axios.get(`https://www.swuapi.com/cards/${cardId}`, { timeout: 8000 });
    const card = response.data;
    if (!card || (!card.id && !card.uuid)) {
      return res.status(404).json({ message: 'Card not found' });
    }
    // Normalize to ISWUCard format
    const frontUrl = card.front_image_url || '';
    const normalized = {
      id: card.uuid || card.id,
      name: card.name || 'Unknown',
      subtitle: card.subtitle || '',
      set: card.set_code || card.set || '',
      set_name: card.set_code || '',
      cardNumber: card.card_number || card.cardNumber || '',
      collector_number: card.collector_number || card.card_number || '',
      type: card.type || '',
      aspects: card.aspects || [],
      cost: card.cost ?? 0,
      power: card.power,
      hp: card.hp,
      rarity: card.rarity || '',
      text: card.text || card.front_text || '',
      traits: card.traits || [],
      // Keyword names as listed by swuapi (e.g. "Sentinel", "Raid"); the frontend shows their rules
      keywords: card.keywords || [],
      arena: card.arena || '',
      image_uris: {
        small: frontUrl,
        normal: frontUrl,
        large: frontUrl,
      },
      frontImageUrl: frontUrl,
      backImageUrl: card.back_image_url || '',
    };
    res.json(normalized);
  } catch (error: any) {
    if (error.response && error.response.status === 404) {
      return res.status(404).json({ message: 'Card not found' });
    }
    logger.error(`Error fetching SWU card ${cardId}:`, error.message);
    res.status(502).json({ message: 'Failed to fetch card data' });
  }
});

router.post('/password-check', async (req: any, res: any) => {
  const { roomId } = req.body;

  try {
    const isPasswordPro = await isRoomPasswordProtected(roomId);
    res.status(200).json({ result: isPasswordPro });
  } catch (error) {
    logger.error('Error checking password: ', error);
    res.status(500).json({ message: 'Failed to check password' });
  }
});

router.post('/create-room', async (req: any, res: any) => {
  try {
    const newRoom = await createRoom({
      roomName: req.body.roomName,
      gameType: Room.gameTypeMapping(req.body.gameType),
      maxPlayers: req.body.maxPlayers,
      password: req.body.password,
      private: req.body.private,
      initialScheduleTTLInSeconds: req.body.initialScheduleTTLInSeconds,
      allowPlayerKicking: req.body.allowPlayerKicking,
      scheduledRoom: true,
    });

    res.status(201).json({ room: newRoom });
  } catch (error) {
    logger.error('Error creating game controller: ', error);
    res.status(422).send(error);
  }
});

/**
 * @swagger
 * /turn-id:
 *   get:
 *     summary: Gest a TURN ID for ice candidates
 *     description: Generates and returns a TURN credential ID for connecting to the TURN server.
 *     responses:
 *       200:
 *         description: Successfully retrieved TURN ID
 *         content:
 *           application/json:
 *             schema:
 *               type: object
 *               properties:
 *                 id:
 *                   type: string
 *                   description: The generated TURN credential ID
 *                   example: "abc123xyz"
 *       500:
 *         description: Failed to generate TURN ID
 */
router.get('/turn-id', async (req: any, res: any) => {
  try {
    //let iceServers:ApiV2010AccountTokenIceServers[] = await getIceServerList();
    const iceServers: any[] = await getIceServerList();
    res.status(200).json({ servers: iceServers });
  } catch (error) {
    logger.info('Error getting turn id: ', error);
    res.status(500).json({ message: 'Failed to get turn id' });
  }
});

export default router;
