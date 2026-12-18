import { ISWUCard } from "./swu-card.interface";

export interface IUser{
    name:string;
    id:string;
    socketId:string;
    type:UserType;
}

export interface IPlayer extends IUser{
    turnOrder:number;
    lifeTotal:number;
    admin?:boolean;
    cameraFlipped:boolean;

    isTakingTurn?: boolean;
    totalTurns: number;
    currentTurnStartTime?: Date;
    totalTurnTime: number;

    isSharingImages?:boolean;
    hasInitiative?:boolean;

    reactionsMuted:boolean;

    // SWU-specific properties
    resources?: number;
    leader?: ISWUCard;
    base?: ISWUCard;
}

export interface ISpectator extends IUser{

}

export enum UserType{
    Player,
    Spectator
}

export enum PlayerProperties{
    lifeTotal = 0,
    sharingImages = 6,
    initiative = 8,
    isAdmin = 10,
    resources = 11
}
