import mongoose from 'mongoose';
import { logger } from '../logger';

if(process.env.MONGODB_URI){
    logger.info("Starting mongoose...")
    const mongoUri = process.env.MONGODB_URI;
    mongoose
      .connect(mongoUri)
      .then(() => logger.info('Connected to MongoDB Atlas'))
      .catch((err) => logger.error('MongoDB connection error:', err));
}else{
    logger.info("Skipping mongo")
}

