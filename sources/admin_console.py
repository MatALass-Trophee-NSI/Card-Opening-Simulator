#Projet : Card Opening Simulator
#Auteurs : Fahreddin, Thyraël, Tristan, Augustin

"""
admin_console.py
Console admin superposable à n'importe quelle surface Pygame.
"""

import pygame
import sqlite3
import time
import os


# Palette
C_BG       = (8,   10,  20,  220)   # fond principal (semi-transparent)
C_HEADER   = (18,  22,  40,  255)   # barre de titre
C_BORDER   = (60,  80, 160,  255)   # bordure bleue électrique
C_INPUT    = (14,  16,  28,  255)   # fond ligne de saisie
C_CURSOR   = (80, 140, 255,  255)   # curseur clignotant
C_TEXT     = (210, 220, 255,  255)  # texte normal
C_MUTED    = (90,  100, 140,  255)  # texte atténué (prompt, historique ancien)
C_OK       = (60,  200,  90,  255)  # succès
C_ERR      = (220,  60,  60,  255)  # erreur
C_WARN     = (220, 170,  40,  255)  # avertissement
C_CMD      = (100, 180, 255,  255)  # commande tapée (historique)
C_PASSWORD = (180, 100, 255,  255)  # prompt mot de passe

PASSWORD    = "nsi2026"             # ← mot de passe de la console
MAX_HISTORY = 80                    # lignes max dans l'historique affiché
CONSOLE_W   = 780
CONSOLE_H   = 420
FONT_SIZE   = 14
LINE_H      = 18

RARITIES_DB = ["Commune", "Rare", "Épique", "Légendaire", "Mythique", "Unique", "Divine"]
RARITY_ALIASES = {
    "commune":    "Commune",
    "c":          "Commune",
    "rare":       "Rare",
    "r":          "Rare",
    "epique":     "Épique",
    "épique":     "Épique",
    "e":          "Épique",
    "legendaire": "Légendaire",
    "légendaire": "Légendaire",
    "l":          "Légendaire",
    "mythique":   "Mythique",
    "m":          "Mythique",
    "unique":     "Unique",
    "u":          "Unique",
    "divine":     "Divine",
    "d":          "Divine",
}

class AdminConsole:
    """Console admin Pygame superposable."""

    def __init__(self, db_path: str, password: str = PASSWORD,
                 get_player_fn=None):
        """
        db_path       : chemin absolu vers game.db
        password      : mot de passe pour ouvrir la console
        get_player_fn : callable() → Player | None
                        Fournit l'objet joueur en mémoire (Card Simulator).
                        Si None, la console ne met à jour que la DB.
        """
        self._db_path      = db_path
        self._password     = password
        self._get_player   = get_player_fn

        # États de la console
        self._state        = "closed"   # "closed" | "password" | "open"
        self._input        = ""         # texte saisi dans le champ actif
        self._history      = []         # [(text, color), ...]
        self._scroll_y     = 0          # lignes scrollées vers le haut
        self._cursor_tick  = 0          # timer clignotement curseur

        # Historique des commandes (flèches haut/bas)
        self._cmd_history  = []
        self._cmd_idx      = -1

        # Police
        self._font = pygame.font.SysFont("consolas", FONT_SIZE)
        if not self._font:
            self._font = pygame.font.SysFont("monospace", FONT_SIZE)

        # Surface semi-transparente
        self._surface = pygame.Surface((CONSOLE_W, CONSOLE_H), pygame.SRCALPHA)

        self._push("Console Admin NSI 2026 — tape 'help' pour la liste des commandes.", C_WARN)
        self._push(f"Connecté à : {os.path.basename(db_path)}", C_MUTED)
        self._push("─" * 60, C_MUTED)

    # API publique
    @property
    def visible(self) -> bool:
        return self._state != "closed"

    def handle_event(self, e) -> bool:
        """
        Retourne True si l'événement a été consommé par la console
        (permet au code appelant de court-circuiter son propre traitement).
        """
        # Touche ² (AZERTY keycode 178) → ouvre le prompt de mot de passe
        if e.type == pygame.KEYDOWN:
            if e.key == 178 or e.unicode == "²":
                if self._state == "closed":
                    self._state = "password"
                    self._input = ""
                    return True
                elif self._state == "open":
                    self._state = "closed"
                    return True

        if self._state == "closed":
            return False

        # Échap → ferme
        if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            if self._state == "password":
                self._state = "closed"
                self._input = ""
            elif self._state == "open":
                self._state = "closed"
            return True

        # Absorber tous les événements quand la console est ouverte
        if self._state in ("password", "open"):
            if e.type == pygame.KEYDOWN:
                self._handle_keydown(e)
            return True

        return False

    def update(self, dt: int):
        if self._state != "closed":
            self._cursor_tick += dt

    def draw(self, screen: pygame.Surface):
        if self._state == "closed":
            return

        sw, sh = screen.get_size()
        cx = (sw - CONSOLE_W) // 2
        cy = (sh - CONSOLE_H) // 2

        self._surface.fill((0, 0, 0, 0))

        if self._state == "password":
            self._draw_password(self._surface)
        elif self._state == "open":
            self._draw_console(self._surface)

        screen.blit(self._surface, (cx, cy))

    # Dessin

    def _draw_password(self, surf: pygame.Surface):
        pw, ph = CONSOLE_W // 2, 120
        ox = (CONSOLE_W - pw) // 2
        oy = (CONSOLE_H - ph) // 2

        # Fond
        s = pygame.Surface((pw, ph), pygame.SRCALPHA)
        s.fill((8, 10, 20, 235))
        pygame.draw.rect(s, C_BORDER, (0, 0, pw, ph), 2, border_radius=10)
        surf.blit(s, (ox, oy))

        # Titre
        t1 = self._font.render("Console Admin", True, C_PASSWORD)
        surf.blit(t1, t1.get_rect(centerx=CONSOLE_W // 2, y=oy + 12))

        t2 = self._font.render("Mot de passe :", True, C_MUTED)
        surf.blit(t2, (ox + 16, oy + 40))

        # Champ mot de passe (masqué)
        display = "●" * len(self._input)
        cursor  = "|" if (self._cursor_tick // 500) % 2 == 0 else ""
        t3 = self._font.render(display + cursor, True, C_TEXT)
        pygame.draw.rect(surf, C_INPUT, (ox + 16, oy + 58, pw - 32, 24), border_radius=4)
        pygame.draw.rect(surf, C_BORDER, (ox + 16, oy + 58, pw - 32, 24), 1, border_radius=4)
        surf.blit(t3, (ox + 20, oy + 60))

        t4 = self._font.render("Entrée pour valider  •  Échap pour annuler", True, C_MUTED)
        surf.blit(t4, t4.get_rect(centerx=CONSOLE_W // 2, y=oy + 92))

    def _draw_console(self, surf: pygame.Surface):
        # Fond principal
        s = pygame.Surface((CONSOLE_W, CONSOLE_H), pygame.SRCALPHA)
        s.fill(C_BG)
        pygame.draw.rect(s, C_BORDER, (0, 0, CONSOLE_W, CONSOLE_H), 2, border_radius=8)
        surf.blit(s, (0, 0))

        # Header
        pygame.draw.rect(surf, C_HEADER, (2, 2, CONSOLE_W - 4, 24), border_radius=6)
        title = self._font.render(
            "Console Admin NSI 2026  [²] ou [Échap] pour fermer", True, C_BORDER
        )
        surf.blit(title, (8, 6))

        # Zone historique
        hist_area_y = 30
        hist_area_h = CONSOLE_H - 30 - 30   # laisse 30px pour la ligne de saisie
        visible_lines = hist_area_h // LINE_H

        # Calcul du scroll
        total = len(self._history)
        start = max(0, total - visible_lines - self._scroll_y)
        end   = max(0, total - self._scroll_y)
        visible = self._history[start:end]

        for i, (text, color) in enumerate(visible):
            y = hist_area_y + i * LINE_H
            # Tronquer si trop long
            max_chars = (CONSOLE_W - 20) // (FONT_SIZE // 2 + 1)
            if len(text) > max_chars:
                text = text[:max_chars - 1] + "…"
            t = self._font.render(text, True, color)
            surf.blit(t, (10, y))

        # Séparateur
        sep_y = CONSOLE_H - 32
        pygame.draw.line(surf, C_BORDER, (8, sep_y), (CONSOLE_W - 8, sep_y), 1)

        # Ligne de saisie
        prompt = self._font.render("> ", True, C_BORDER)
        surf.blit(prompt, (8, sep_y + 7))

        cursor = "|" if (self._cursor_tick // 500) % 2 == 0 else " "
        cmd_text = self._font.render(self._input + cursor, True, C_TEXT)
        surf.blit(cmd_text, (28, sep_y + 7))

        # Scrollbar (si nécessaire)
        if total > visible_lines:
            ratio  = visible_lines / total
            bar_h  = max(20, int((hist_area_h) * ratio))
            scroll_ratio = self._scroll_y / max(1, total - visible_lines)
            bar_y  = hist_area_y + int((hist_area_h - bar_h) * (1 - scroll_ratio))
            pygame.draw.rect(surf, C_MUTED,
                             (CONSOLE_W - 8, bar_y, 4, bar_h), border_radius=2)

    # Saisie clavier

    def _handle_keydown(self, e):
        if self._state == "password":
            self._handle_password_key(e)
        elif self._state == "open":
            self._handle_console_key(e)

    def _handle_password_key(self, e):
        if e.key == pygame.K_RETURN:
            if self._input == self._password:
                self._state = "open"
                self._input = ""
                self._push("Accès accordé. Bienvenue.", C_OK)
                self._push_help_hint()
            else:
                self._input = ""
                self._push("Mot de passe incorrect.", C_ERR)
                self._state = "closed"
        elif e.key == pygame.K_BACKSPACE:
            self._input = self._input[:-1]
        elif e.unicode and e.unicode.isprintable() and len(self._input) < 32:
            self._input += e.unicode

    def _handle_console_key(self, e):
        if e.key == pygame.K_RETURN:
            cmd = self._input.strip()
            self._input = ""
            self._scroll_y = 0
            if cmd:
                self._cmd_history.append(cmd)
                self._cmd_idx = -1
                self._push(f"> {cmd}", C_CMD)
                self._execute(cmd)

        elif e.key == pygame.K_BACKSPACE:
            self._input = self._input[:-1]

        elif e.key == pygame.K_UP:
            if self._cmd_history:
                self._cmd_idx = min(self._cmd_idx + 1, len(self._cmd_history) - 1)
                self._input = self._cmd_history[-(self._cmd_idx + 1)]

        elif e.key == pygame.K_DOWN:
            if self._cmd_idx > 0:
                self._cmd_idx -= 1
                self._input = self._cmd_history[-(self._cmd_idx + 1)]
            else:
                self._cmd_idx = -1
                self._input = ""

        elif e.key == pygame.K_PAGEUP:
            self._scroll_y = min(self._scroll_y + 5, max(0, len(self._history) - 5))

        elif e.key == pygame.K_PAGEDOWN:
            self._scroll_y = max(0, self._scroll_y - 5)

        elif e.unicode and e.unicode.isprintable() and len(self._input) < 120:
            self._input += e.unicode
            self._scroll_y = 0

    # Exécution des commandes

    def _execute(self, raw: str):
        parts = raw.strip().split()
        if not parts:
            return
        cmd = parts[0].lower()

        try:
            # Aide
            if cmd == "help":
                self._cmd_help()

            elif cmd == "clear":
                self._history.clear()
                self._scroll_y = 0

            elif cmd == "info":
                self._cmd_info()

            # Pièces
            elif cmd == "give" and len(parts) >= 3 and parts[1].lower() == "coins":
                self._cmd_give_coins(parts[2])

            elif cmd == "set" and len(parts) >= 3 and parts[1].lower() == "coins":
                self._cmd_set_coins(parts[2])

            elif cmd == "reset" and len(parts) >= 2 and parts[1].lower() == "coins":
                self._cmd_set_coins("0")

            # Cartes
            elif cmd == "give" and len(parts) >= 3 and parts[1].lower() == "card":
                # give card <id|rarity> [qty]
                qty = int(parts[3]) if len(parts) >= 4 else 1
                self._cmd_give_card(parts[2], qty)

            elif cmd == "give" and len(parts) >= 2 and parts[1].lower() == "cards":
                # give cards <rarity> <qty>
                if len(parts) < 4:
                    self._push("Usage : give cards <rarity> <quantité>", C_ERR)
                else:
                    self._cmd_give_cards_rarity(parts[2], parts[3])

            # Coffres
            elif cmd == "give" and len(parts) >= 3 and parts[1].lower() == "chests":
                self._cmd_give_chests(parts[2])

            elif cmd == "set" and len(parts) >= 3 and parts[1].lower() == "chests":
                self._cmd_set_stat("chests_opened", parts[2])

            # Fusions
            elif cmd == "set" and len(parts) >= 3 and parts[1].lower() == "fusions":
                self._cmd_set_stat("fusions_attempted", parts[2])

            # Daily
            elif cmd == "reset" and len(parts) >= 2 and parts[1].lower() == "daily":
                self._cmd_reset_daily()

            elif cmd == "set" and len(parts) >= 3 and parts[1].lower() == "streak":
                self._cmd_set_stat("daily_current_streak", parts[2])

            # Succès
            elif cmd == "unlock" and len(parts) >= 2 and parts[1].lower() == "all":
                self._cmd_unlock_all_achievements()

            elif cmd == "reset" and len(parts) >= 2 and parts[1].lower() == "achievements":
                self._cmd_reset_achievements()

            # Stats rapides
            elif cmd == "set" and len(parts) >= 3 and parts[1].lower() == "playtime":
                self._cmd_set_stat("play_time_seconds", parts[2])

            elif cmd == "set" and len(parts) >= 3 and parts[1].lower() == "carddex":
                self._cmd_fill_carddex(parts[2])

            # Inconnu
            else:
                self._push(f"Commande inconnue : '{raw}'  (tape 'help')", C_ERR)

        except (IndexError, ValueError) as ex:
            self._push(f"Erreur de syntaxe : {ex}", C_ERR)
        except Exception as ex:
            self._push(f"Erreur : {ex}", C_ERR)

    # Commandes individuelles

    def _cmd_help(self):
        lines = [
            ("-- PIÈCES -----------------------------------------", C_BORDER),
            ("  give coins <n>           Ajoute n pièces",          C_TEXT),
            ("  set  coins <n>           Définit les pièces à n",    C_TEXT),
            ("  reset coins              Remet les pièces à 0",      C_TEXT),
            ("-- CARTES -----------------------------------------", C_BORDER),
            ("  give card <id>  [qty]    Donne qty fois la carte #id", C_TEXT),
            ("  give card <rarity> [qty] Donne qty cartes aléatoires de cette rareté", C_TEXT),
            ("  give cards <rarity> <n>  Alias raccourci",           C_TEXT),
            ("    Raretés : c/commune  r/rare  e/epique",             C_MUTED),
            ("             l/legendaire  m/mythique  u/unique  d/divine", C_MUTED),
            ("-- PROGRESSION ----------------------------------------", C_BORDER),
            ("  give chests <n>          Ajoute n aux coffres ouverts", C_TEXT),
            ("  set  chests <n>          Définit les coffres ouverts", C_TEXT),
            ("  set  fusions <n>         Définit les fusions tentées", C_TEXT),
            ("  reset daily              Remet le cooldown daily à 0", C_TEXT),
            ("  set   streak <n>         Définit le streak quotidien", C_TEXT),
            ("  set   playtime <sec>     Définit le temps de jeu (s)", C_TEXT),
            ("-- SUCCÈS -----------------------------------------", C_BORDER),
            ("  unlock all               Débloque tous les succès",   C_TEXT),
            ("  reset achievements       Supprime tous les succès",   C_TEXT),
            ("-- DIVERS -----------------------------------------", C_BORDER),
            ("  info                     Affiche les stats du joueur", C_TEXT),
            ("  set carddex full         Ajoute toutes les cartes au CardDex", C_TEXT),
            ("  clear                    Vide l'historique",          C_TEXT),
            ("  help                     Affiche ce message",         C_TEXT),
        ]
        for text, color in lines:
            self._push(text, color)

    def _push_help_hint(self):
        self._push("Tape 'help' pour la liste des commandes.", C_MUTED)
        self._push("Flèches ↑↓ = historique  •  PageUp/Dn = scroll", C_MUTED)

    def _cmd_info(self):
        pid, stats = self._fetch_player_stats()
        if not stats:
            self._push("Aucun joueur en base.", C_ERR)
            return
        self._push(f"Joueur #{pid} — {stats.get('username', '?')}", C_OK)
        self._push(f"  Pièces         : {stats.get('coins', 0)}", C_TEXT)
        self._push(f"  Pièces gagnées : {stats.get('coins_earned', 0)}", C_TEXT)
        self._push(f"  Coffres ouverts: {stats.get('chests_opened', 0)}", C_TEXT)
        self._push(f"  Cartes obtenues: {stats.get('cards_obtained', 0)}", C_TEXT)
        self._push(f"  Fusions        : {stats.get('fusions_attempted', 0)} ({stats.get('fusions_success', 0)} réussies)", C_TEXT)
        self._push(f"  Streak daily   : {stats.get('daily_current_streak', 0)} (record : {stats.get('daily_best_streak', 0)})", C_TEXT)
        self._push(f"  Temps de jeu   : {stats.get('play_time_seconds', 0)}s", C_TEXT)
        self._push(f"  Succès         : {stats.get('achievements_unlocked', 0)}", C_TEXT)

    def _cmd_give_coins(self, amount_str: str):
        amount = int(amount_str)
        if amount <= 0:
            self._push("La quantité doit être positive.", C_ERR)
            return
        pid = self._get_player_id()
        if pid is None:
            return
        self._db_exec("""
            UPDATE PLAYER_STATS
            SET coins        = coins + ?,
                coins_earned = coins_earned + ?
            WHERE player_id = ?
        """, (amount, amount, pid))
        self._sync_player_coins(pid)
        new = self._fetch_coins(pid)
        self._push(f"+{amount} pièces ajoutées. Total : {new}", C_OK)

    def _cmd_set_coins(self, amount_str: str):
        amount = int(amount_str)
        if amount < 0:
            self._push("Valeur négative non autorisée.", C_ERR)
            return
        pid = self._get_player_id()
        if pid is None:
            return
        self._db_exec("""
            UPDATE PLAYER_STATS SET coins = ? WHERE player_id = ?
        """, (amount, pid))
        self._sync_player_coins(pid)
        self._push(f"Pièces définies à {amount}.", C_OK)

    def _cmd_give_card(self, identifier: str, qty: int):
        if qty <= 0 or qty > 500:
            self._push("Quantité invalide (1–500).", C_ERR)
            return
        pid = self._get_player_id()
        if pid is None:
            return

        # Identifier = numérique (card_id) ou rareté
        if identifier.isdigit():
            card_id = int(identifier)
            card = self._fetch_card_by_id(card_id)
            if not card:
                self._push(f"Carte #{card_id} introuvable.", C_ERR)
                return
            self._give_cards_to_player(pid, [card] * qty)
            self._push(f"{qty}x '{card['name']}' ({card['rarity']}) ajoutée(s).", C_OK)
        else:
            # Rareté
            rarity = RARITY_ALIASES.get(identifier.lower())
            if not rarity:
                self._push(f"Rareté '{identifier}' inconnue. (c/r/e/l/m/u/d)", C_ERR)
                return
            cards = self._fetch_random_cards(rarity, qty)
            if not cards:
                self._push(f"Aucune carte {rarity} en base.", C_ERR)
                return
            self._give_cards_to_player(pid, cards)
            self._push(f"{len(cards)}x cartes {rarity} ajoutées à l'inventaire.", C_OK)

    def _cmd_give_cards_rarity(self, rarity_str: str, qty_str: str):
        self._cmd_give_card(rarity_str, int(qty_str))

    def _cmd_give_chests(self, amount_str: str):
        amount = int(amount_str)
        if amount <= 0:
            self._push("Quantité positive requise.", C_ERR)
            return
        pid = self._get_player_id()
        if pid is None:
            return
        self._db_exec("""
            UPDATE PLAYER_STATS SET chests_opened = chests_opened + ?
            WHERE player_id = ?
        """, (amount, pid))
        self._push(f"+{amount} coffres ouverts (statistique uniquement).", C_OK)

    def _cmd_set_stat(self, column: str, value_str: str):
        """Met à jour une colonne numérique de PLAYER_STATS."""
        value = int(value_str)
        pid   = self._get_player_id()
        if pid is None:
            return
        # Whitelist pour éviter injection SQL
        allowed = {
            "chests_opened", "fusions_attempted", "fusions_success", "fusions_failed",
            "daily_current_streak", "daily_best_streak", "play_time_seconds",
            "cards_obtained", "coins_earned", "coins_spent",
        }
        if column not in allowed:
            self._push(f"Colonne '{column}' non autorisée.", C_ERR)
            return
        self._db_exec(f"UPDATE PLAYER_STATS SET {column} = ? WHERE player_id = ?",
                      (value, pid))
        self._push(f"{column} = {value}", C_OK)

    def _cmd_reset_daily(self):
        pid = self._get_player_id()
        if pid is None:
            return
        self._db_exec("""
            UPDATE PLAYER_STATS SET last_daily_timestamp = 0 WHERE player_id = ?
        """, (pid,))
        # Sync objet en mémoire si disponible
        player = self._get_player() if self._get_player else None
        if player:
            player.stats.last_daily_timestamp = 0
        self._push("Cooldown daily remis à zéro. Récompense disponible immédiatement.", C_OK)

    def _cmd_unlock_all_achievements(self):
        pid = self._get_player_id()
        if pid is None:
            return
        # Charger tous les achievement_id depuis la table ACHIEVEMENTS
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        cur  = conn.cursor()
        cur.execute("SELECT achievement_id FROM ACHIEVEMENTS")
        all_ids = [row["achievement_id"] for row in cur.fetchall()]
        conn.close()

        if not all_ids:
            self._push("Aucun succès défini en base (table ACHIEVEMENTS vide).", C_WARN)
            return

        now = int(time.time())
        conn = sqlite3.connect(self._db_path)
        cur  = conn.cursor()
        unlocked = 0
        with conn:
            for ach_id in all_ids:
                cur.execute("""
                    INSERT OR IGNORE INTO PLAYER_ACHIEVEMENTS (player_id, achievement_id, unlocked_at)
                    VALUES (?, ?, ?)
                """, (pid, ach_id, now))
                if cur.rowcount > 0:
                    unlocked += 1
            cur.execute("""
                UPDATE PLAYER_STATS SET achievements_unlocked = ? WHERE player_id = ?
            """, (len(all_ids), pid))
        conn.close()

        # Sync objet mémoire
        player = self._get_player() if self._get_player else None
        if player:
            player.stats.achievements = set(all_ids)
            player.stats.achievements_unlocked = len(all_ids)

        self._push(f"{unlocked} nouveaux succès débloqués ({len(all_ids)} total).", C_OK)

    def _cmd_reset_achievements(self):
        pid = self._get_player_id()
        if pid is None:
            return
        self._db_exec("DELETE FROM PLAYER_ACHIEVEMENTS WHERE player_id = ?", (pid,))
        self._db_exec("""
            UPDATE PLAYER_STATS SET achievements_unlocked = 0 WHERE player_id = ?
        """, (pid,))
        player = self._get_player() if self._get_player else None
        if player:
            player.stats.achievements.clear()
            player.stats.achievements_unlocked = 0
        self._push("Tous les succès réinitialisés.", C_WARN)

    def _cmd_fill_carddex(self, arg: str):
        if arg.lower() != "full":
            self._push("Usage : set carddex full", C_ERR)
            return
        pid = self._get_player_id()
        if pid is None:
            return
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        cur  = conn.cursor()
        cur.execute("SELECT card_id FROM CARDS")
        all_cards = [row["card_id"] for row in cur.fetchall()]
        conn.close()

        now = int(time.time())
        conn = sqlite3.connect(self._db_path)
        cur  = conn.cursor()
        added = 0
        with conn:
            for cid in all_cards:
                cur.execute("""
                    INSERT OR IGNORE INTO PLAYER_CARDDEX (player_id, card_id, discovered_at)
                    VALUES (?, ?, ?)
                """, (pid, cid, now))
                if cur.rowcount > 0:
                    added += 1
        conn.close()

        # Sync mémoire
        player = self._get_player() if self._get_player else None
        if player:
            player.carddex.collected_cards = set(all_cards)

        self._push(f"{added} cartes ajoutées au CardDex ({len(all_cards)} total).", C_OK)

    # Helpers DB

    def _db_exec(self, sql: str, params=()):
        conn = sqlite3.connect(self._db_path)
        try:
            with conn:
                conn.execute(sql, params)
        finally:
            conn.close()

    def _get_player_id(self) -> int | None:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        cur  = conn.cursor()
        cur.execute("SELECT player_id FROM PLAYERS ORDER BY player_id LIMIT 1")
        row = cur.fetchone()
        conn.close()
        if not row:
            self._push("Aucun joueur en base de données.", C_ERR)
            return None
        return row["player_id"]

    def _get_player(self):
        """Retourne l'objet Player en mémoire si disponible."""
        if self._get_player is None:
            return None
        try:
            return self._get_player()
        except Exception:
            return None

    def _fetch_player_stats(self) -> tuple:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        cur  = conn.cursor()
        cur.execute("""
            SELECT p.player_id, p.username, s.*
            FROM PLAYERS p
            JOIN PLAYER_STATS s ON p.player_id = s.player_id
            ORDER BY p.player_id LIMIT 1
        """)
        row = cur.fetchone()
        conn.close()
        if not row:
            return (None, None)
        d = dict(row)
        return (d["player_id"], d)

    def _fetch_coins(self, pid: int) -> int:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        cur  = conn.cursor()
        cur.execute("SELECT coins FROM PLAYER_STATS WHERE player_id = ?", (pid,))
        row = cur.fetchone()
        conn.close()
        return row["coins"] if row else 0

    def _fetch_card_by_id(self, card_id: int) -> dict | None:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        cur  = conn.cursor()
        cur.execute("SELECT * FROM CARDS WHERE card_id = ?", (card_id,))
        row = cur.fetchone()
        conn.close()
        return dict(row) if row else None

    def _fetch_random_cards(self, rarity: str, qty: int) -> list:
        import random
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        cur  = conn.cursor()
        cur.execute("SELECT * FROM CARDS WHERE rarity = ?", (rarity,))
        rows = cur.fetchall()
        conn.close()
        if not rows:
            return []
        return [dict(random.choice(rows)) for _ in range(qty)]

    def _give_cards_to_player(self, pid: int, cards: list):
        """Insère les cartes en DB (PLAYER_CARDS + PLAYER_CARDDEX + PLAYER_RARITY_STATS)."""
        now  = int(time.time())
        conn = sqlite3.connect(self._db_path)
        cur  = conn.cursor()
        with conn:
            for card in cards:
                cid    = card["card_id"] if isinstance(card, dict) else card.card_id
                rarity = card["rarity"]  if isinstance(card, dict) else card.rarity.name

                cur.execute("""
                    INSERT INTO PLAYER_CARDS (player_id, card_id, quantity)
                    VALUES (?, ?, 1)
                    ON CONFLICT(player_id, card_id) DO UPDATE SET quantity = quantity + 1
                """, (pid, cid))

                cur.execute("""
                    INSERT OR IGNORE INTO PLAYER_CARDDEX (player_id, card_id, discovered_at)
                    VALUES (?, ?, ?)
                """, (pid, cid, now))

                cur.execute("""
                    UPDATE PLAYER_RARITY_STATS
                    SET obtained = obtained + 1
                    WHERE player_id = ? AND rarity = ?
                """, (pid, rarity))

            # Mettre à jour le compteur total
            cur.execute("""
                UPDATE PLAYER_STATS
                SET cards_obtained = cards_obtained + ?
                WHERE player_id = ?
            """, (len(cards), pid))
        conn.close()

        # Sync objet mémoire si disponible
        player = self._get_player() if self._get_player else None
        if player:
            import sys, os
            sys.path.insert(0, os.path.join(os.path.dirname(self._db_path),
                                             "..", "apps", "card_simulator", "core"))
            try:
                from card import Card, Rarity
                RARITY_MAP = {
                    "Commune": Rarity.COMMUNE, "Rare": Rarity.RARE,
                    "Épique": Rarity.ÉPIQUE, "Légendaire": Rarity.LÉGENDAIRE,
                    "Mythique": Rarity.MYTHIQUE, "Unique": Rarity.UNIQUE,
                    "Divine": Rarity.DIVINE,
                }
                for card_dict in cards:
                    if isinstance(card_dict, dict):
                        rarity_enum = RARITY_MAP.get(card_dict["rarity"], Rarity.COMMUNE)
                        c = Card(
                            card_id=card_dict["card_id"], name=card_dict["name"],
                            rarity=rarity_enum, category=None,
                            stat1=card_dict.get("stat1", 0),
                            stat2=card_dict.get("stat2", 0),
                            stat3=card_dict.get("stat3", 0),
                            description=card_dict.get("description", ""),
                            author=card_dict.get("author", ""),
                            image_path=card_dict.get("image_path", ""),
                        )
                        player.inventory.add_card(c)
                        player.carddex.add_card(c)
                        player.stats.cards_obtained += 1
                        player.stats.cards_by_rarity[rarity_enum] += 1
            except ImportError:
                pass  # Mode launcher : pas de Card importable, DB suffisante

    def _sync_player_coins(self, pid: int):
        """Synchronise les pièces de l'objet Player en mémoire avec la DB."""
        player = self._get_player() if self._get_player else None
        if player:
            player.coins = self._fetch_coins(pid)

    # Utilitaires

    def _push(self, text: str, color=None):
        if color is None:
            color = C_TEXT
        # Découper les longues lignes automatiquement
        max_len = 90
        while len(text) > max_len:
            self._history.append((text[:max_len], color))
            text = "  " + text[max_len:]
        self._history.append((text, color))
        if len(self._history) > MAX_HISTORY:
            self._history = self._history[-MAX_HISTORY:]