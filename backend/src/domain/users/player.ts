import { UserType } from "../interfaces/IGame";
import { User } from "./user";
import { Type } from "class-transformer";

export class Player extends User {
    turnOrder: number;
    admin:boolean;

    lifeTotal:number;
    isTakingTurn: boolean;
    isDead:boolean = false;
    totalTurns: number;
    @Type(() => Date)
    currentTurnStartTime: Date;
    totalTurnTime: number;

    @Type(() => Date)
    lastEffectTime:Date;

    isSharingImages:boolean = true;
    hasInitiative:boolean = false;

    // SWU-specific property
    resources:number;

    constructor(name:string, socketId:string, turnOrder:number, startingLifeTotal:number) {
        super(name,socketId,UserType.Player);

        this.turnOrder = turnOrder;
        this.lifeTotal = startingLifeTotal;

        this.totalTurns = 0;
        this.totalTurnTime = 0;
    }

    setAdmin(isAdmin: boolean){
        this.admin = isAdmin;
    }
}
