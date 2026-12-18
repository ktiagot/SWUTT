import MongoLog, { IMongoLog } from '../models/log-model';

/** Stores a client log in MongoDB when SAVE_LOGS=true; otherwise returns an empty object. */
export const logMessage = async(log:IMongoLog):Promise<Record<string, never> | IMongoLog>=>{
    if(process.env.SAVE_LOGS !== 'true'){
        return {};
    }

    const newLog = new MongoLog(log);
    return await newLog.save();
}