import { IPlayingCard } from "../../interfaces/IPlayingCard";
import {GameType} from "../../interfaces/IGame";

export class Game {
    startingLifeTotal = 20;
    active:boolean = false;
    sharedCards:IPlayingCard[] = [];
    gameType: GameType = GameType.Game;
    searchTag:string = "game";
    coinImagePathPrefix:string = "swu"
    name:string = "game";
    classifierActive:boolean = false;
    transcribeActive:boolean = true;
    startedAt!:Date;
}
