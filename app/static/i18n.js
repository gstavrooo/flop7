/* Flop7 i18n — every visible UI string lives here (spec 6.9).
 * `en` and `de` must have exactly the same key set; tests/test_i18n.py
 * verifies parity and that every API error message from engine.py is present.
 */
(function () {
  "use strict";

  const EN = Object.freeze({
    "tagline": "Push your luck. Hit, stay, win.",
    "nav.rules": "Rules",
    "nav.language": "Language",
    "nav.soundOn": "Sound on",
    "nav.soundOff": "Sound off",
    "nav.themeLight": "Theme: light",
    "nav.themeDark": "Theme: dark",
    "nav.toolbar": "Toolbar",
    "nav.skipToControls": "Skip to controls",
    "nav.newGame": "New game",
    "nav.history": "History",
    "loading.title": "Loading game …",
    "setup.starting": "Starting …",

    "setup.title": "New game",
    "table.aria": "Game table",
    "table.title": "Game table",
    "dock.aria": "Controls",
    "setup.namesLabel": "Players",
    "setup.namesPlaceholder": "Player name",
    "setup.playerName": "Player {n}",
    "setup.addSeat": "Add player",
    "setup.removeSeat": "Remove player {n}",
    "setup.botChip": "🤖 Bot",
    "setup.hotseat": "Hot-seat (one device)",
    "setup.addBot": "Add a bot",
    "setup.difficulty": "Bot difficulty",
    "setup.difficulty.cautious": "Cautious — stays early",
    "setup.difficulty.normal": "Normal",
    "setup.difficulty.greedy": "Greedy — pushes longer",
    "setup.start": "Start game",
    "setup.hint": "2 to 6 players including the bot. One device can play every seat.",
    "setup.previewOne": "{names} — 1 player",
    "setup.previewMany": "{names} — {count} players",
    "setup.errorEmpty": "Enter at least two players.",
    "setup.errorTooMany": "At most 6 players including the bot.",
    "setup.errorName": "Each name must be 1 to 20 characters.",
    "setup.errorDuplicate": "Each player needs a different name.",

    "dock.round": "Round {round}",
    "dock.deck": "Deck: {count}",
    "dock.yourTurn": "Your turn — hit or stay!",
    "dock.yourTurnName": "{name}'s turn — hit or stay!",
    "dock.thinking": "{name} is thinking …",
    "dock.waiting": "Waiting for {name} …",
    "dock.target": "Choose a target for {card}:",
    "dock.targetChoice": "Target {n}: {name}",
    "dock.spectator": "You are watching this game.",
    "dock.break": "Round over — start the next one.",

    "table.total": "Total: {total} (target 200+)",
    "table.score": "Round: {score}",
    "table.numbers": "{count} / 7 unique numbers",
    "table.second": "Second Chance ready",
    "table.you": "you",
    "table.dealHint": "Opening deal: every player starts with one face-up card.",
    "table.cardHint": "Tap a card to see what it does.",
    "card.label": "Card: {card}",
    "cardName.freeze": "Freeze",
    "cardName.flip3": "Flip Three",
    "cardName.second": "Second Chance",
    "table.target": "target",
    "status.frozen": "frozen",
    "status.stayed": "stayed",
    "status.bust": "bust",
    "status.thinking": "thinking …",
    "status.finished": "round finished",
    "newCard": "New card: {card}",

    "event.draws": "{name} draws {card}.",
    "event.bust": "{name} busts with {card}.",
    "event.secondUsed": "{name} uses Second Chance.",
    "event.secondGained": "{name} takes a Second Chance.",
    "event.gives": "{name} passes Second Chance to {target}.",
    "event.freezes": "{name} freezes {target}.",
    "event.flip3": "{name} plays Flip Three on {target}.",
    "event.flop7": "{name} hits Flip 7!",
    "event.reshuffle": "The discard pile is reshuffled.",
    "event.next": "Round {round} starts.",

    "action.hit": "Hit",
    "action.stay": "Stay",
    "action.next": "Next round",
    "action.rematch": "Rematch",
    "action.invite": "Invite",

    "round.title": "Round {round} finished",
    "round.result": "{name}: {points} points",
    "round.flop7": "Flip 7 bonus!",
    "winner.title": "{name} wins!",
    "winner.margin": "by {margin} points",
    "tie.title": "It's a tie — another round!",

    "connection.lost": "Connection lost — reconnecting …",
    "connection.waking": "Waking up the table — the first request can take a minute …",
    "action.tryAgain": "Try again",
    "storage.unavailable": "Browser storage is blocked — invites and settings last only until this tab closes.",

    "invite.title": "Invite players",
    "invite.intro": "Send each link to its player. Anyone with the link can play that seat — do not post it publicly.",
    "invite.self": "This device",
    "invite.bot": "Bot — no invite needed",
    "invite.seat": "Seat {n}: {name}",
    "invite.copy": "Copy",
    "invite.copied": "Link copied",
    "invite.copyAll": "Copy all links",
    "invite.copyAllDone": "All links copied",
    "invite.keepSafe": "Keep these links private — anyone with a link can play that seat.",
    "invite.copyFailed": "Copy failed — select the link and copy it manually.",
    "invite.share": "Share",
    "invite.qr": "QR",
    "invite.qrAlt": "QR code for this invite link",
    "invite.close": "Done",

    "rules.title": "How to play",
    "rules.turnTitle": "Your turn",
    "rules.turn": "Hit to draw one card, or stay to bank your score. Turns pass card by card.",
    "rules.duplicateTitle": "Duplicate numbers",
    "rules.duplicate": "Drawing a number you already hold busts the round (0 points) unless a Second Chance protects you.",
    "rules.modifiersTitle": "Modifiers",
    "rules.modifiers": "+N adds N points at once. x2 doubles your numbers before +N is added.",
    "rules.flop7Title": "Flip 7",
    "rules.flop7": "Hold 7 different numbers to score +15 and end the round for everyone immediately.",
    "rules.actionsTitle": "Action cards",
    "rules.actions": "Freeze banks a target's score and sits them out. Flip Three lets a target draw up to three cards. Second Chance saves one bust. Action cards drawn during Flip Three are played by the target afterwards.",
    "rules.targetTitle": "Targets",
    "rules.target": "Freeze, Flip Three and Second Chance may ask you to pick a target — choose one of the highlighted seats.",
    "rules.roundTitle": "End of a round",
    "rules.round": "When everyone is finished, round scores are added to totals. Anyone at the table can start the next round.",
    "rules.winTitle": "Winning",
    "rules.win": "First to 200+ points and sole leader wins. A tie at 200+ plays another round.",
    "rules.keys": "Shortcuts: H = hit, S = stay, 1–6 = pick a target, ? = rules, Esc = close a dialog.",
    "card.title": "Card explanation",
    "card.number": "A number adds its value to your score. Drawing it twice busts you unless you have a Second Chance.",
    "card.plus": "+N adds N points to your round score right away.",
    "card.x2": "x2 doubles the sum of your numbers; +N modifiers are added afterwards.",
    "card.freeze": "Freeze makes the chosen target bank their score and sit out the rest of the round.",
    "card.flip3": "Flip Three makes the chosen target draw up to three cards; action cards drawn are played afterwards.",
    "card.second": "Second Chance saves you from one duplicate number this round, then it is discarded.",

    "history.title": "Game history",
    "history.empty": "No moves yet.",
    "history.line": "Round {round}: {name} {action}",
    "history.lineNoRound": "{name} {action}",
    "history.action.hit": "hits",
    "history.action.stay": "stays",
    "history.action.next": "starts round",
    "history.action.target": "targets",
    "history.action.rematch": "rematches",

    "leave.confirm": "Leave this unfinished game?",
    "error.network": "Cannot reach the server.",
    "error.moveUncertain": "The move may have gone through. The board was refreshed; choose again.",
    "error.gameOver": "game is over",
    "error.startNextRound": "start the next round first",
    "error.roundRunning": "round is still running",
    "error.notYourTurn": "not your turn",
    "error.chooseTarget": "choose a target first",
    "error.nothingToTarget": "nothing to target",
    "error.notYourDecision": "not your decision",
    "error.invalidTarget": "invalid target",
    "error.noCardsLeft": "no cards left",
    "error.tooManyAutomatic": "too many automatic moves",
    "error.badPlayerCount": "a game needs 2 to 6 players including the optional bot",
    "error.tokenRequired": "this device does not control that seat",
    "error.gameNotFound": "game not found",
    "error.staleWrite": "game changed in the meantime, reload and try again",
    "error.badNames": "each name must be 1 to 20 characters after trimming",
    "error.duplicateNames": "each player needs a different name",
    "error.badBotDifficulty": "unknown bot difficulty",
    "error.rematchUnavailable": "rematch is only available after a win",
    "error.notReady": "not ready",
    "error.unknown": "Something went wrong — please try again.",
    "error.invalidRequest": "invalid request"
  });

  const DE = Object.freeze({
    "tagline": "Noch eine wagen. Stoppen. Gewinnen.",
    "nav.rules": "Regeln",
    "nav.language": "Sprache",
    "nav.soundOn": "Ton an",
    "nav.soundOff": "Ton aus",
    "nav.themeLight": "Design: hell",
    "nav.themeDark": "Design: dunkel",
    "nav.toolbar": "Werkzeugleiste",
    "nav.skipToControls": "Zur Steuerung springen",
    "nav.newGame": "Neues Spiel",
    "nav.history": "Verlauf",
    "loading.title": "Spiel wird geladen …",
    "setup.starting": "Startet …",

    "setup.title": "Neues Spiel",
    "table.aria": "Spieltisch",
    "table.title": "Spieltisch",
    "dock.aria": "Steuerung",
    "setup.namesLabel": "Spieler",
    "setup.namesPlaceholder": "Spielername",
    "setup.playerName": "Spieler {n}",
    "setup.addSeat": "Spieler hinzufügen",
    "setup.removeSeat": "Spieler {n} entfernen",
    "setup.botChip": "🤖 Bot",
    "setup.hotseat": "Alle an einem Gerät",
    "setup.addBot": "Bot hinzufügen",
    "setup.difficulty": "Bot-Stärke",
    "setup.difficulty.cautious": "Vorsichtig — steigt früh aus",
    "setup.difficulty.normal": "Normal",
    "setup.difficulty.greedy": "Gierig — spielt länger",
    "setup.start": "Spiel starten",
    "setup.hint": "2 bis 6 Spieler inklusive Bot. Ein Gerät kann alle Plätze spielen.",
    "setup.previewOne": "{names} — 1 Spieler",
    "setup.previewMany": "{names} — {count} Spieler",
    "setup.errorEmpty": "Gib mindestens zwei Spieler ein.",
    "setup.errorTooMany": "Maximal 6 Spieler inklusive Bot.",
    "setup.errorName": "Jeder Name muss 1 bis 20 Zeichen lang sein.",
    "setup.errorDuplicate": "Jeder Spieler braucht einen anderen Namen.",

    "dock.round": "Runde {round}",
    "dock.deck": "Stapel: {count}",
    "dock.yourTurn": "Du bist dran — Noch eine oder Stopp.",
    "dock.yourTurnName": "{name} ist dran — Noch eine oder Stopp.",
    "dock.thinking": "{name} überlegt …",
    "dock.waiting": "Warten auf {name} …",
    "dock.target": "Wähle ein Ziel für {card}:",
    "dock.targetChoice": "Ziel {n}: {name}",
    "dock.spectator": "Du schaust diesem Spiel zu.",
    "dock.break": "Runde vorbei — starte die nächste.",

    "table.total": "Gesamt: {total} (Ziel 200+)",
    "table.score": "Runde: {score}",
    "table.numbers": "{count} / 7 verschiedene Zahlenkarten",
    "table.second": "Second Chance bereit",
    "table.you": "du",
    "table.dealHint": "Erstverteilung: Jeder Spieler beginnt mit einer offenen Karte.",
    "table.cardHint": "Tippe auf eine Karte, um sie zu erklären.",
    "card.label": "Karte: {card}",
    "cardName.freeze": "Freeze",
    "cardName.flip3": "Flip Three",
    "cardName.second": "Second Chance",
    "table.target": "Ziel",
    "status.frozen": "eingefroren",
    "status.stayed": "ausgestiegen",
    "status.bust": "verzockt",
    "status.thinking": "überlegt …",
    "status.finished": "Runde beendet",
    "newCard": "Neue Karte: {card}",

    "event.draws": "{name} zieht {card}.",
    "event.bust": "{name} verzockt sich mit {card}.",
    "event.secondUsed": "{name} nutzt Second Chance.",
    "event.secondGained": "{name} bekommt Second Chance.",
    "event.gives": "{name} gibt Second Chance an {target}.",
    "event.freezes": "{name} friert {target} ein.",
    "event.flip3": "{name} spielt Flip Three auf {target}.",
    "event.flop7": "{name} schafft Flip 7!",
    "event.reshuffle": "Der Ablagestapel wird neu gemischt.",
    "event.next": "Runde {round} beginnt.",

    "action.hit": "Noch eine",
    "action.stay": "Stopp",
    "action.next": "Nächste Runde",
    "action.rematch": "Revanche",
    "action.invite": "Einladen",

    "round.title": "Runde {round} beendet",
    "round.result": "{name}: {points} Punkte",
    "round.flop7": "Flip 7-Bonus!",
    "winner.title": "{name} gewinnt!",
    "winner.margin": "mit {margin} Punkten Vorsprung",
    "tie.title": "Unentschieden — eine weitere Runde!",

    "connection.lost": "Verbindung verloren — erneuter Versuch …",
    "connection.waking": "Der Tisch wird geweckt — die erste Anfrage kann eine Minute dauern …",
    "action.tryAgain": "Erneut versuchen",
    "storage.unavailable": "Browser-Speicher blockiert — Einladungen und Einstellungen gelten nur bis zum Schließen dieses Tabs.",

    "invite.title": "Spieler einladen",
    "invite.intro": "Sende jeden Link an die richtige Person. Wer den Link hat, kann diesen Platz spielen — teile ihn nicht öffentlich.",
    "invite.self": "Dieses Gerät",
    "invite.bot": "Bot — keine Einladung nötig",
    "invite.seat": "Platz {n}: {name}",
    "invite.copy": "Kopieren",
    "invite.copied": "Link kopiert",
    "invite.copyAll": "Alle Links kopieren",
    "invite.copyAllDone": "Alle Links kopiert",
    "invite.keepSafe": "Behalte diese Links für dich — wer einen Link hat, kann diesen Platz spielen.",
    "invite.copyFailed": "Kopieren fehlgeschlagen — wähle den Link aus und kopiere ihn manuell.",
    "invite.share": "Teilen",
    "invite.qr": "QR",
    "invite.qrAlt": "QR-Code für diesen Einladungslink",
    "invite.close": "Fertig",

    "rules.title": "Spielanleitung",
    "rules.turnTitle": "Dein Zug",
    "rules.turn": "„Noch eine“ gibt dir eine weitere Karte; „Stopp“ beendet deine Runde und sichert deine Punkte. Die Plätze wechseln Karte für Karte.",
    "rules.duplicateTitle": "Doppelte Zahlen",
    "rules.duplicate": "Ziehst du eine Zahlenkarte, die du schon hast, bist du verzockt (0 Punkte) — außer eine Second Chance schützt dich.",
    "rules.modifiersTitle": "Bonuskarten",
    "rules.modifiers": "+N-Bonuskarten addieren sofort N Punkte. Die x2-Bonuskarte verdoppelt die Summe deiner Zahlenkarten, danach kommen die +N-Bonuskarten dazu.",
    "rules.flop7Title": "Flip 7",
    "rules.flop7": "Halte 7 verschiedene Zahlenkarten für +15 Punkte — die Runde endet sofort für alle.",
    "rules.actionsTitle": "Aktionskarten",
    "rules.actions": "Freeze sichert die Punkte eines Ziels und lässt es aussteigen. Flip Three lässt ein Ziel bis zu drei Karten ziehen. Second Chance rettet vor einem Verzocken. Aktionskarten aus Flip Three spielt das Ziel danach.",
    "rules.targetTitle": "Ziele",
    "rules.target": "Freeze, Flip Three und Second Chance können ein Ziel verlangen — wähle einen der markierten Plätze.",
    "rules.roundTitle": "Rundenende",
    "rules.round": "Wenn alle fertig sind, kommen die Rundenpunkte zu den Gesamtpunkten. Jeder am Tisch kann die nächste Runde starten.",
    "rules.winTitle": "Gewinnen",
    "rules.win": "Wer zuerst 200+ Punkte hat und allein führt, gewinnt. Bei Gleichstand ab 200 gibt es eine weitere Runde.",
    "rules.keys": "Tastenkürzel: H = Noch eine, S = Stopp, 1–6 = Ziel wählen, ? = Regeln, Esc = Dialog schließen.",
    "card.title": "Kartenerklärung",
    "card.number": "Eine Zahlenkarte addiert ihren Wert zu deinen Punkten. Ziehst du sie doppelt, bist du verzockt — außer mit Second Chance.",
    "card.plus": "+N-Bonuskarte addiert sofort N Punkte zu deinen Rundenpunkten.",
    "card.x2": "x2 verdoppelt die Summe deiner Zahlenkarten; +N-Bonuskarten kommen danach dazu.",
    "card.freeze": "Freeze lässt das gewählte Ziel seine Punkte sichern und für den Rest der Runde aussteigen.",
    "card.flip3": "Flip Three lässt das gewählte Ziel bis zu drei Karten ziehen; gezogene Aktionskarten werden danach gespielt.",
    "card.second": "Second Chance rettet dich in dieser Runde vor einer doppelten Zahlenkarte, dann wird sie abgelegt.",

    "history.title": "Spielverlauf",
    "history.empty": "Noch keine Züge.",
    "history.line": "Runde {round}: {name} {action}",
    "history.lineNoRound": "{name} {action}",
    "history.action.hit": "zieht",
    "history.action.stay": "bleibt stehen",
    "history.action.next": "startet die Runde",
    "history.action.target": "wählt ein Ziel",
    "history.action.rematch": "fordert eine Revanche",

    "leave.confirm": "Dieses unfertige Spiel verlassen?",
    "error.network": "Server nicht erreichbar.",
    "error.moveUncertain": "Der Zug kann angekommen sein. Das Spiel wurde neu geladen — bitte erneut wählen.",
    "error.gameOver": "das Spiel ist vorbei",
    "error.startNextRound": "zuerst die nächste Runde starten",
    "error.roundRunning": "die Runde läuft noch",
    "error.notYourTurn": "du bist nicht dran",
    "error.chooseTarget": "zuerst ein Ziel wählen",
    "error.nothingToTarget": "kein Ziel vorhanden",
    "error.notYourDecision": "nicht deine Entscheidung",
    "error.invalidTarget": "ungültiges Ziel",
    "error.noCardsLeft": "keine Karten mehr",
    "error.tooManyAutomatic": "zu viele automatische Züge",
    "error.badPlayerCount": "ein Spiel braucht 2 bis 6 Spieler inklusive des optionalen Bots",
    "error.tokenRequired": "dieses Gerät steuert diesen Platz nicht",
    "error.gameNotFound": "Spiel nicht gefunden",
    "error.staleWrite": "das Spiel hat sich inzwischen geändert — neu laden und erneut versuchen",
    "error.badNames": "jeder Name muss nach dem Trimmen 1 bis 20 Zeichen lang sein",
    "error.duplicateNames": "Jeder Spieler braucht einen anderen Namen.",
    "error.badBotDifficulty": "unbekannte Bot-Stärke",
    "error.rematchUnavailable": "Revanche ist nur nach einem Sieg möglich",
    "error.notReady": "nicht bereit",
    "error.unknown": "Etwas ist schiefgelaufen — bitte erneut versuchen.",
    "error.invalidRequest": "ungültige Anfrage"
  });

  const DICTS = Object.freeze({ en: EN, de: DE });
  let current = "en";

  function detect() {
    const stored = window.Flop7Storage && window.Flop7Storage.get("language");
    if (stored === "en" || stored === "de") return stored;
    const nav = (navigator.language || "").toLowerCase();
    return nav.startsWith("de") ? "de" : "en";
  }

  function t(key, vars) {
    const dict = DICTS[current] || EN;
    let text = Object.prototype.hasOwnProperty.call(dict, key) ? dict[key] : key;
    if (vars) {
      Object.keys(vars).forEach(function (name) {
        text = text.split("{" + name + "}").join(String(vars[name]));
      });
    }
    return text;
  }

  function apply(root) {
    const scope = root || document;
    scope.querySelectorAll("[data-i18n]").forEach(function (el) {
      el.textContent = t(el.getAttribute("data-i18n"));
    });
    scope.querySelectorAll("[data-i18n-aria]").forEach(function (el) {
      el.setAttribute("aria-label", t(el.getAttribute("data-i18n-aria")));
    });
    scope.querySelectorAll("[data-i18n-placeholder]").forEach(function (el) {
      el.setAttribute("placeholder", t(el.getAttribute("data-i18n-placeholder")));
    });
    scope.querySelectorAll("[data-i18n-title]").forEach(function (el) {
      el.setAttribute("title", t(el.getAttribute("data-i18n-title")));
    });
  }

  function setLanguage(lang) {
    if (!DICTS[lang]) return;
    current = lang;
    document.documentElement.lang = lang;
    if (window.Flop7Storage) window.Flop7Storage.set("language", lang);
    apply(document);
    document.dispatchEvent(new CustomEvent("flop7:languagechange", { detail: { language: lang } }));
  }

  function cycleLanguage() {
    setLanguage(current === "en" ? "de" : "en");
  }

  current = detect();
  document.documentElement.lang = current;

  window.Flop7I18n = Object.freeze({
    t: t,
    apply: apply,
    setLanguage: setLanguage,
    cycleLanguage: cycleLanguage,
    getLanguage: function () { return current; },
    dictionaries: DICTS
  });
})();
