import { Room } from "../rooms/room";
import { GameError, GameErrorSeverity, GameErrorType, GameEvent, GameType, IGameEvent, IModifyPlayerProperty, PlayerProperties } from "../interfaces/IGame";
import { Player } from "../users/player";
import { IPlayingCard, slimCard } from "../interfaces/ICards";
import { Type } from "class-transformer";
import { IKickPlayerResponse } from "../interfaces/IKickPlayerReponse";

export class Game {

    startingLifeTotal = 20;
    active:boolean = false;

    sharedCards:IPlayingCard[] = [];

    gameType: GameType;
    
    @Type(() => Date)
    startedAt:Date;

    public event(gameEvent: IGameEvent, room: Room): any {
        switch (gameEvent.event) {
            case GameEvent.RandomizePlayerOrder:
                return this.randomizePlayerOrder(room.players);
            case GameEvent.ModifyPlayerProperty:
                return this.modifyPlayerProperty(gameEvent, room);
            case GameEvent.StartGame:
                return this.startGame(room);
            case GameEvent.ResetGame:
                return this.startGame(room);
            case GameEvent.EndCurrentTurn:
                return this.endCurrentTurn(room);
            case GameEvent.ShareCard:
                return this.shareCard(gameEvent);
            case GameEvent.FlipCoins:
                return this.flipCoins(gameEvent);
            case GameEvent.RollDice:
                return this.rollDice(gameEvent);
            case GameEvent.PlayEffect:
                return this.playEffect(gameEvent, room);
            case GameEvent.SetPlayerTurnOrders:
                return this.setPlayerTurnOrders(gameEvent, room);
            case GameEvent.KickPlayer:
                return this.kickPlayer(gameEvent, room);
        }
    }

    /** Hook for game types to set per-player defaults (base game: none). */
    setPlayerDefaults(_player: Player, _room: Room){
    }

    startGame(room: Room):Room{
        //if(this.active){return null;}

        for(let x = 0; x < room.players.length; x++){
            room.players[x].isTakingTurn = false;
            room.players[x].totalTurns = 0;
            room.players[x].totalTurnTime = 0;
            room.players[x].currentTurnStartTime = null;
            room.players[x].hasInitiative = false;
            room.players[x].lifeTotal = this.startingLifeTotal;
            room.players[x].isDead = false;
        }

        const firstPlayer:Player = room.players.find(p=> p.turnOrder == 0);
        this.startPlayerTurn(firstPlayer, room);

        this.active = true;
        this.startedAt = new Date();

        return room;
    }

    endCurrentTurn(room:Room){
        if(!this.active){return null;}

        const currentPlayer = room.players.find(p=>p.isTakingTurn == true);

        const nextPlayer = this.findNextPlayer(currentPlayer,room);

        if(nextPlayer != null){
            this.startPlayerTurn(nextPlayer, room);
        }

        return room.players;
    }

    startPlayerTurn(nextPlayer: Player,room:Room){
        const currentPlayer = room.players.find(p=>p.isTakingTurn == true);

        if(currentPlayer){
            // if the players turn was less than 500 ms dont count it as a turn and dont count the totalturntime, this is to prevent messing up averages when people are spamming pass turn
            if(new Date().getTime() - currentPlayer.currentTurnStartTime.getTime() < 1500){
                // currentPlayer.totalTurns--;
            }else{
                currentPlayer.totalTurnTime += new Date().getTime() - currentPlayer.currentTurnStartTime.getTime();
                currentPlayer.totalTurns++;
            }

            currentPlayer.currentTurnStartTime = null;
            currentPlayer.isTakingTurn = false;
        }

        nextPlayer.currentTurnStartTime = new Date();
        nextPlayer.isTakingTurn = true;
    }

    findNextPlayer = (currentPlayer: Player, room:Room, tries:number = 1):Player=>{
        let tr = currentPlayer.turnOrder + tries;
        if(tr >= room.players.length){
            //tr = (tr - currentPlayer.turnOrder) - tries;
            tr = tr-room.players.length;
        }

        const nextPlayer = room.players.find(p=> (p.turnOrder == tr && !p.isDead))
        if(!nextPlayer){
            if(tries >= room.players.length){
                return null;
            }else{
                return this.findNextPlayer(currentPlayer,room,tries+1);
            }
        }else{
            return nextPlayer;
        }
    }

    // dont allow players to modify anything when the game hasn't started unless its a private property
    modifyPlayerPropertySecurityCheck = (gameEvent: IGameEvent)=>{
        if(!this.active && !gameEvent.isPrivate){
            throw new GameError(GameErrorType.GameNotStarted, "The game has not started yet. Please start the game.",GameErrorSeverity.Error);
        }
    }

    modifyPlayerProperty(gameEvent: IGameEvent, room: Room): Player[] {
        this.modifyPlayerPropertySecurityCheck(gameEvent);

        const modifyEvent:IModifyPlayerProperty = gameEvent.payload; 
        const callingPlayer = gameEvent.callingPlayer;
        const updatedPlayers: Player[] = [callingPlayer];

        switch(modifyEvent.property){
            case PlayerProperties.lifeTotal:
                callingPlayer.lifeTotal += modifyEvent.amountToModify;
                callingPlayer.isDead = callingPlayer.lifeTotal <= 0 ? true : false;
                break;
            case PlayerProperties.sharingImages:
               callingPlayer.isSharingImages = modifyEvent.value;
                break;
            case PlayerProperties.isAdmin: {
                const newAdmin = room.setNewAdmin(modifyEvent.value, callingPlayer)
                updatedPlayers.push(newAdmin);
                this.sendMessage(" gave admin privileges to " + newAdmin.name, gameEvent);
                break;
            }
        }
        
        return updatedPlayers;
    }

    public kickPlayer(gameEvent: IGameEvent, room:Room):IKickPlayerResponse{

        //room will handle removing player
        const kickedPlayer:Player = room.kickPlayer(gameEvent);

        //modify turn orders (remove 1 from every players turn order for each player above the removed players order)
        room.players.forEach((player:Player)=>{
            if(player.turnOrder > kickedPlayer.turnOrder){
                player.turnOrder--;
            }
        })

        //if we just kicked the player whos turn it was just choose the first player (players will figure out whos turn it should be)
        const currentPlayer = room.players.find(p=>p.isTakingTurn == true);
        if(!currentPlayer){
            this.startPlayerTurn(room.players[0],room);
        }
    
        this.sendMessage(`${gameEvent.callingPlayer.name} has kicked ${kickedPlayer.name}. Adios!`, gameEvent);

        return {kickedPlayer, players: room.players }
    }

    setPlayerTurnOrders(gameEvent: IGameEvent, room:Room){
        if(!gameEvent.callingPlayer.admin){
            throw new GameError(GameErrorType.GenericWarning, "Only admins can change player order!",GameErrorSeverity.Error);
        }

        room.players.forEach((player:Player)=>{
            const incomingPlayer:Player = gameEvent.payload.find((p:Player) => p.id === player.id);
            player.turnOrder = incomingPlayer.turnOrder;
        })
        
        return room.players;
    }

    randomizePlayerOrder(players: Player[]) {
        if (players.length > 1) {
            const turnOrder = this.generateRandomNumbers(players.length);
            for (let x = 0; x < players.length; x++) {
                players[x].turnOrder = turnOrder[x];
            }
        }

        return players;
    }

    generateRandomNumbers(x: number) {
        // Create an array containing numbers from 0 to x
        const numbers = [];
        for (let i = 0; i < x; i++) {
            numbers.push(i);
        }

        // Shuffle the array to randomize the order of the numbers
        for (let i = numbers.length - 1; i > 0; i--) {
            const j = Math.floor(Math.random() * (i + 1));
            [numbers[i], numbers[j]] = [numbers[j], numbers[i]]; // Swap elements
        }

        // Return the shuffled array
        return numbers;
    }
    
    shareCard = (gameEvent: IGameEvent)=>{
        const card = gameEvent.payload || {};
        // Who shared it: receivers show it in their history as "shared by X".
        if (gameEvent.callingPlayer) {
            card.sharedById = gameEvent.callingPlayer.id;
            card.sharedBy = gameEvent.callingPlayer.name;
        }
        const sameShare = (c: IPlayingCard) =>
            c.id == card.id && (c.scannedSide || 'front') == (card.scannedSide || 'front') && c.sharedById == card.sharedById;

        // Ignore double clicks on "share" (same player, same card and side, among the last few).
        const numberOfCardsBackToCheck = 3;
        for(let x = 0; x < numberOfCardsBackToCheck && x < this.sharedCards.length; x++){
            if(sameShare(this.sharedCards[x])){
                throw new GameError(GameErrorType.GenericWarning, "Card shared recently", GameErrorSeverity.Warning); 
            }
        }

        this.sharedCards.unshift(slimCard(card));

        return card;
    }


    flipCoins = (gameEvent: IGameEvent): any=>{
        const coinFlips: string[] = [];
        for(let x = 0; x < gameEvent.payload.coinsToFlip; x++){
            const flipResult = Math.random() < 0.5 ? 'heads' : 'tails';
            coinFlips.push(flipResult)
        }

        const message = `flipped ${coinFlips.length} coin${coinFlips.length == 1 ? '' : 's'}: ${coinFlips.join(', ')}`
        this.sendMessage(message, gameEvent);
        
        return {
            results: coinFlips
        }
    }

    rollDice = (gameEvent: IGameEvent): any=>{
        const diceRolls: string[] = [];
        for(let x = 0; x < gameEvent.payload.dicesToRoll; x++){
            const sidedDice:number = gameEvent.payload.sidedDice;
            diceRolls.push(Math.ceil(Math.random() * sidedDice) + "");
        }

        const message = `rolled a D${gameEvent.payload.sidedDice}: ${diceRolls.join(', ')}`
        this.sendMessage(message, gameEvent)


        return {
            results: diceRolls
        }
    }

    playEffect = (gameEvent: IGameEvent, room:Room): any => {
        if(!room.reactionsEnabled){
            throw new GameError(
                GameErrorType.GenericWarning,
                `Reactions are not enabled for this game`,
                GameErrorSeverity.Warning
            );
        }

        const now = new Date();
        
        // make sure the user isnt spamming reactions
        if (gameEvent.callingPlayer.lastEffectTime) {
            const timeDifference = now.getTime() - gameEvent.callingPlayer.lastEffectTime.getTime();

            const waitTimeInSeconds = 8; // required wait time in seconds
            const remainingTime = waitTimeInSeconds - Math.floor(timeDifference / 1000);

            if (timeDifference < waitTimeInSeconds * 1000) { 
                throw new GameError(
                    GameErrorType.GenericWarning,
                    `You must wait ${remainingTime} seconds before another reaction`,
                    GameErrorSeverity.Warning
                );
            }
        } 

        gameEvent.callingPlayer.lastEffectTime = now;
    
        return gameEvent.payload;
    }

    private sendMessage(message: string, gameEvent: IGameEvent){
        gameEvent.messages.push({
            text: message,
            date: new Date(),
            player: gameEvent.callingPlayer
        });
    }


}