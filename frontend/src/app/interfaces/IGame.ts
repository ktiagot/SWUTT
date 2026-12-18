import { IPlayer, PlayerProperties } from "./IPlayer";

export interface IGameEvent {
    callingPlayer?:IPlayer;
    event: GameEvent | LocalGameEvent;
    payload?:any;
    response?: any;
}

//needs to be synced with back end
export enum GameEvent{
    RandomizePlayerOrder = 0,
    ModifyPlayerProperty = 1,
    StartGame = 2,
    ResetGame = 3,
    EndCurrentTurn = 4,
    ShareCard = 5,
    FlipCoins = 9,
    PlayEffect = 10,
    SetPlayerTurnOrders = 11,
    RollDice = 15,
    KickPlayer = 16,
    ToggleInitiative = 18,
    SetLeader = 19,
    SetBase = 20,
    ModifyResources = 21
}

//fine to change on front end only
export enum LocalGameEvent{
    FlipCoins,
    PlayReaction,
    RejoinGame,
    ShareCard
}

// Preserve order of enums!
export enum GameType{
    Game,
    StarWarsUnlimited
}

export interface IModifyPlayerProperty{
    property:PlayerProperties;
    amountToModify?:number;
    value?:any;
}

export interface IGameError {
    type: GameErrorType;
    severity: GameErrorSeverity;
    message:string;
}

export enum GameErrorSeverity{
    Warning,
    Error,
}

export enum GameErrorType{
    GameNotStarted,
    InvalidAction,
    NoRoomName,
    InvalidPassword,
    GenericWarning,
    RoomFull,
    EnteringBannedRoom
}

export interface IAlert{
    type: 'success' | 'error' | 'info' | 'warning';
    message: string;
    id: number;
    params?: Record<string, string>;
}

export interface ILog{
    message:string;
    data?:any;
    source:string;
    application:string;
    severity:string;
}

export interface ICoinFlipResults{
    results:string[]
}