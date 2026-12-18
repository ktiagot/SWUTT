import { Player } from "../users/player";
import { IUser } from "./IPlayer";


export interface IKickPlayerResponse {
    kickedPlayer?:IUser;
    players?: Player[];
}