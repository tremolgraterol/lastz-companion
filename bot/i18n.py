"""i18n minimo para la UI (dashboard + config_gui).

ui_lang en config.json / config.local.json:
  'es' | 'en'  -> idioma fijo
  'auto' (default) -> espanol solo si Windows esta en espanol; si no, ingles

Uso: from i18n import _ ;  text= _('Cerrar')
La clave es el texto en espanol (fuente de verdad); EN traduce, falta -> es.
"""
import json, os, sys

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
FROZEN = getattr(sys, 'frozen', False)
BASE_DIR = os.path.dirname(sys.executable) if FROZEN else HERE


def _load_ui_lang():
    cfg = {}
    for fn in ('config.json', 'config.local.json'):
        try:
            with open(os.path.join(BASE_DIR, fn), encoding='utf-8') as f:
                cfg.update(json.load(f))
        except Exception:
            pass
    l = str(cfg.get('ui_lang', 'auto')).lower()
    if l in ('es', 'en'):
        return l
    try:
        import ctypes
        lid = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
        return 'es' if lid == 0x0A else 'en'
    except Exception:
        return 'en'


_LANG = _load_ui_lang()

EN = {
    # --- cabecera / botones ---
    '🎮 juego': '🎮 game', 'juego: ': 'game: ',
    '⚔ VS hoy': '⚔ VS today', 'VS hoy: ': 'VS today: ',
    'CORRIENDO': 'RUNNING', 'CERRADO': 'CLOSED',
    'ACTIVO': 'ACTIVE', 'INACTIVO': 'INACTIVE',
    'hace %ds': '%ds ago', 'sin log': 'no log',
    '%s miembros': '%s members',
    '%s [%s]\n%s miembros': '%s [%s]\n%s members',
    '↻ Reiniciar bot': '↻ Restart bot',
    '⟳ Reiniciar app': '⟳ Restart app',
    'Cerrar': 'Close',
    # --- pestanas ---
    '  📊 Estado  ': '  📊 Status  ',
    '  👥 Actividad  ': '  👥 Activity  ',
    '  📈 Informes  ': '  📈 Reports  ',
    '  🔬 Tech  ': '  🔬 Tech  ',
    '  📜 Logs  ': '  📜 Logs  ',
    'Rama': 'Branch', 'Progreso': 'Progress', 'Etapa': 'Stage',
    'Costo': 'Cost', 'Badges': 'Badges', 'Guía / Prioridad': 'Guide / Priority',
    'Asesor privado de tecnología (nunca se envía al chat)':
    'Private tech advisor (never sent to chat)',
    'Asesor privado de tecnología (esperando captura del watch)':
    'Private tech advisor (waiting for watch capture)',
    'Recomendación de hoy (según tus ramas reales y el manual)':
    "Today's recommendation (based on your real branches & guide)",
    '%s%d ramas leídas (%s) · solo privado, nunca al chat':
    '%s%d branches read (%s) · private only, never sent to chat',
    '  ℹ️ Acerca de  ': '  ℹ️ About  ',
    # --- tarjetas estado ---
    '🎮 JUEGO': '🎮 GAME', 'ALIANZA': 'ALLIANCE', '🛡️ ALIANZA': '🛡️ ALLIANCE',
    '👤 JUGADOR': '👤 PLAYER', '👥 MIEMBROS ONLINE': '👥 MEMBERS ONLINE',
    '👥 ONLINE': '👥 ONLINE', '🤖 WATCH': '🤖 WATCH',
    '📋 ACTIVIDAD': '📋 ACTIVITY',
    '⚔ VS HOY': '⚔ VS TODAY', '📋 ÚLTIMA ACTIVIDAD': '📋 LAST ACTIVITY',
    '🏆 MIS KPIs EN LA ALIANZA (posición interna)':
    '🏆 MY ALLIANCE KPIs (alliance rank)',
    '⚔ VS HOY (alianza)': '⚔ VS TODAY (alliance)',
    '🏆 VS SEMANA (alianza)': '🏆 VS WEEK (alliance)',
    '⭐ SCORE GENERAL (alianza)': '⭐ OVERALL SCORE (alliance)',
    '💪 PODER (alianza)': '💪 POWER (alliance)',
    '💀 MATANZAS (alianza)': '💀 KILLS (alliance)',
    '🤝 CONTRIBUCIÓN (alianza)': '🤝 CONTRIBUTION (alliance)',
    'esperando snapshot…': 'waiting for snapshot…',
    'sin puntos aún': 'no points yet',
    'Domingo · cierre semanal VS': 'Sunday · weekly VS settlement',
    'nuevo día · esperando snapshot VS': 'new day · waiting for VS snapshot',
    '⚔ DUELO VS HOY (alianza)': '⚔ TODAY\'S VS DUEL (alliance)',
    '⚔ CIERRE SEMANAL VS (alianza)': '⚔ WEEKLY VS RESULTS (alliance)',
    'Cierre %s · Días ganados: %d–%d (%d días)':
    'Settlement %s · Days won: %d–%d (%d days)',
    '📊 SALUD DE LA ALIANZA + ACTIVIDAD RECIENTE':
    '📊 ALLIANCE HEALTH + RECENT WATCH ACTIVITY',
    'Últimos eventos del bot (en vivo):': 'Recent bot events (live):',
    'Sin eventos recientes aún…': 'No recent events yet…',
    'Top 5 hoy en la alianza:': 'Alliance Top 5 today:',
    'Top 5 de la semana en la alianza:': 'Alliance Top 5 this week:',
    'Esperando snapshot del duelo de hoy…': 'Waiting for today\'s duel snapshot…',
    'Ganando +%s': 'Leading +%s',
    'Abajo -%s': 'Behind -%s',
    'Empate': 'Tied',
    'Último corte: %s': 'Last snapshot: %s',
    'Tú': 'You', 'Alianza': 'Alliance',
    'Nos %s vs %s': 'Us %s vs %s',
    'hoy +%s': 'today +%s',
    'Watch activo cada ~45s: ayudas · hospital · correo · regalos · radar · chat · alertas · VS  |  Detalle en vivo → Logs':
    'Watch runs every ~45s: helps · hospital · mail · gifts · radar · chat · alerts · VS  |  Live details → Logs',
    '−Poder': '−Power', 'Granjas': 'Farms', 'Activos': 'Active', 'Medios': 'Mid',
    'Eficientes': 'Efficient',
    'Qué hace el bot ahora': 'What the bot does now',
    'El watch trabaja solo cada ~45s:\n\n'
    '• Ayuda a todos los aliados (puntos de alianza)\n'
    '• Repara colas terminadas + cura heridos del hospital\n'
    '• Reclama correo, regalos, radar, tareas, recursos\n'
    '• Responde chats de alianza / R4-R5 (según config)\n'
    '• Avisa si te atacan (notificación Windows + sonido)\n'
    '• Guarda snapshots VS para el ranking semanal\n\n'
    'Todo se ve en vivo en la pestaña Logs.':
    'The watch works alone every ~45s:\n\n'
    '• Helps all allies (alliance points)\n'
    '• Repairs finished queues + heals hospital wounded\n'
    '• Claims mail, gifts, radar, tasks, resources\n'
    '• Answers alliance / R4-R5 chats (per config)\n'
    '• Alerts you when attacked (Windows notification + sound)\n'
    '• Saves VS snapshots for the weekly ranking\n\n'
    'Everything is live in the Logs tab.',
    # --- actividad ---
    'cargando…': 'loading…', 'Actualizar': 'Refresh',
    'Jugador': 'Player', 'Estado': 'Status',
    'Min hoy': 'Min today', 'Min sem': 'Min wk', 'VS sem': 'VS wk',
    'Puntos VS sem': 'VS pts wk',
    '%d online ahora · %.1fh hoy entre todos · datos vivos '
    '(presencia_log + vs/)':
    '%d online now · %.1fh today across everyone · live data '
    '(presencia_log + vs/)',
    'EN LÍNEA': 'ONLINE',
    'En línea': 'Online', 'Offline': 'Offline', 'Estado:': 'Status:',
    'Semana': 'Week', 'Total': 'Total', 'Ses.': 'Sess.',
    'Última vez': 'Last seen', 'ahora': 'now',
    'hace %dm': '%dm ago', 'hace %dh': '%dh ago',
    '%d online · %.1fh hoy · %.1fh sem · %.1fh acum.':
    '%d online · %.1fh today · %.1fh wk · %.1fh total',
    'Reportes imagen (semanal) ↓': 'Image reports (weekly) ↓',
    'PRESENCIA — mapa día × hora (reporte semanal)':
    'PRESENCE — day × hour map (weekly report)',
    'ACTIVIDAD — análisis semanal (reporte)':
    'ACTIVITY — weekly analysis (report)',
    # --- informes ---
    'VS semanal por jugador (snapshots del watch)':
    'Weekly VS per player (watch snapshots)',
    'Reporte de alianza (Poder · Matanzas · Contribución · VS)':
    'Alliance report (Power · Kills · Contribution · VS)',
    'Seguimiento general (Actividad · Deltas · Contribución · VS)':
    'General tracking (Activity · Deltas · Contribution · VS)',
    'Rango': 'Rank', 'Contrib. sem': 'Wk contrib', 'Contrib. hoy': 'Day contrib',
    'Contrib.': 'Contrib.', 'Horas': 'Hours', 'ΔPoder': 'ΔPower',
    'Filtro:': 'Filter:',
    'Élite': 'Elite', 'Eficiente': 'Efficient', 'Activo': 'Active',
    'Medio': 'Mid', 'Sin aporte': 'No output', 'Inactivo': 'Inactive',
    'Nuevo': 'New', 'Granja': 'Farm',
    'Ex-miembro': 'Former', 'Ex-miembros': 'Former', 'Ex': 'Former',
    'Ficha del jugador': 'Player Card',
    '📋 Copiar nombre': '📋 Copy name',
    '📄 Copiar ficha': '📄 Copy summary',
    '📊 Copiar historial': '📊 Copy history',
    '🔎 Abrir ficha del jugador': '🔎 Open player card',
    '✓ Copiado al portapapeles': '✓ Copied to clipboard',
    'Historial de métricas': 'Metrics history',
    'Historial Duelo VS': 'VS Duel history',
    'Fecha': 'Date', 'Tema': 'Theme', 'Puntos': 'Score', 'Pos': 'Rank',
    'Última presencia:': 'Last presence:',
    'Doble clic o clic derecho en un jugador para abrir ficha / copiar':
    'Double-click or right-click a player to open card / copy',
    'Sin alianza': 'No alliance',
    'Baneado': 'Banned',
    'Ahora en:': 'Now in:',
    'renombrado →': 'renamed →',
    'Pérdida de poder': 'Power loss', 'Élite / Activos': 'Elite / Active',
    'Inactivos': 'Inactive', 'Nuevos': 'New',
    'Guerra': 'War', 'Abandono': 'Drop',
    '%d · Total: %+.1fM (Guerra: %d · Abandono: %d)':
    '%d · Total: %+.1fM (War: %d · Drop: %d)',
    ' · Sin aporte: %d': ' · No output: %d',
    ' · -poder: %d': ' · -power: %d',
    'VS 4sem': '4w VS', ' · VS 4sem: %d/4': ' · 4w VS: %d/4',
    'Off': 'Off',
    '%d jugadores · esperando snapshot de poder/matanzas/contrib (~45s)':
    '%d players · waiting for power/kills/contrib snapshot (~45s)',
    'sin datos aún': 'no data yet',
    'Semana:': 'Week:',
    'Día:': 'Day:',
    'Consolidado (sem)': 'Consolidated (wk)',
    'Contrib. día': 'Day contrib',
    'VS día': 'Day VS',
    'sin datos': 'no data',
    'sin datos para %s': 'no data for %s',
    'Sin datos registrados para este día': 'No data recorded for this day',
    'Exportar CSV': 'Export CSV',
    'Exportado: %s': 'Exported: %s',
    'Configuración': 'Settings',
    'Generar imágenes del domingo': 'Generate Sunday images',
    'Abrir carpeta': 'Open folder',
    'INFORME SEMANAL — baremo + deltas':
    'WEEKLY REPORT — scorecard + deltas',
    'BAREMO DE CARGOS — evaluación de oficiales':
    'OFFICER SCORECARD — leadership review',
    'sin imagen — genera el reporte': 'no image — generate the report',
    # --- config_gui ---
    'lastz-companion — Configuración': 'lastz-companion — Settings',
    'LM Studio (lms.exe):': 'LM Studio (lms.exe):',
    'Modelo de IA (LLM):': 'AI Model (LLM):',
    'sugerir — solo muestra en consola (no envía)':
    'suggest — console only (does not send)',
    'auto — responde solo + aviso diario VS':
    'auto — replies automatically + daily VS tip',
    'apagado — no lee ni responde chats':
    'off — does not read or reply to chats',
    'Modo del chat:': 'Chatbot mode:',
    'Espera entre respuestas (seg):': 'Auto-reply cooldown (sec):',
    'Salas de chat:': 'Chat rooms:',
    'Idioma del bot (avisos/noticias):': 'Bot language (tips/news):',
    'Idioma de la interfaz:': 'Interface language:',
    'Tope donación con diamantes/día:': 'Daily diamond donation cap:',
    'IA habilitada (responder preguntas)': 'AI enabled (answer questions)',
    'Automatización VS / SvS (aplica en caliente)':
    'VS / SvS Automation (live hot-reload)',
    'Semana de ahorro / Defensa SvS (pausa avisos y aceleradores VS)':
    'SvS Save / Defense Week (pauses VS tips & VS speedups)',
    'Aviso diario del VS en el chat': 'Daily VS tip in alliance chat',
    'Publicar aviso VS en el tablón': 'Post VS tip to Notice board',
    'Aceleradores auto en días VS (Mié/Vie)':
    'Auto speedups on VS days (Wed/Fri)',
    'Acelerar curas del hospital': 'Speed up hospital heals',
    'Guardar radar en Jue/Dom (para Vie/Lun)':
    'Save radar on Thu/Sun (for Fri/Mon)',
    'Alertas de ataque entrante (aviso + sonido)':
    'Incoming attack alerts (notification + sound)',
    'Token Ko-fi (webhook.site):': 'Ko-fi token (webhook.site):',
    'Token de verificación Ko-fi:': 'Ko-fi verify token:',
    'Revisión Ko-fi (seg):': 'Ko-fi poll interval (sec):',
    'Agradecer donaciones Ko-fi en el chat': 'Thank Ko-fi donors in chat',
    'Guardar': 'Save', 'Descargar modelo': 'Download model',
    'Probar IA': 'Test AI',
    'Abrir base de conocimiento': 'Open knowledge base',
    'Recursos generados': 'Generated resources',
    'Exportar métricas (ranking)': 'Export metrics (ranking)',
    'Informe de presencia': 'Presence report',
    'Abrir carpeta de datos': 'Open data folder',
    'Base de datos y respaldos (automático semanal)':
    'Database & backups (automatic weekly)',
    'El bot guarda respaldos semanales automáticos cada 6h en ranking/backups/.':
    'The bot saves automatic weekly backups every 6h in ranking/backups/.',
    'Respaldar ahora': 'Backup now',
    'Restaurar…': 'Restore…',
    'Carpeta': 'Folder',
    'Sin respaldos aún': 'No backups yet',
    'Respaldo creado: %s': 'Backup created: %s',
    'No se encontró la base de datos para respaldar.':
    'Database not found to back up.',
    'Restaurar respaldo': 'Restore backup',
    'No hay ningún respaldo seleccionado.': 'No backup selected.',
    'Confirmar restauración': 'Confirm restore',
    '¿Restaurar la base de datos desde "%s"?\n\n'
    'Se guardará primero una copia de seguridad automática de tu base actual '
    '(lastz_pre_restore_*.db) antes de aplicar el cambio.':
    'Restore the database from "%s"?\n\n'
    'An automatic safety copy of your current database '
    '(lastz_pre_restore_*.db) will be saved first before applying changes.',
    'Base restaurada desde %s — pulsa Actualizar en Informes.':
    'Database restored from %s — click Refresh in Reports.',
    'Restauración completa': 'Restore complete',
    'Se restauró "%s" correctamente.\nPulsa "Actualizar" en Informes o reinicia la app.':
    'Restored "%s" successfully.\nClick "Refresh" in Reports or restart the app.',
    'Error al restaurar: %s': 'Restore error: %s',
    'Error al restaurar': 'Restore error',
    'Ubica lms.exe': 'Locate lms.exe', 'Ejecutable': 'Executable',
    'Guardado — el bot aplica los cambios automáticamente (~15s).':
    'Saved — bot applies changes automatically (~15s).',
    'No se encontró lms.exe — revisa la ruta.':
    'lms.exe not found — check the path.',
    'Ejecutando...': 'Running...',
    'Descarga:': 'Download:', 'Prueba:': 'Test:',
    'Presencia:': 'Presence:',
    # --- baremo (informes) ---
    'Miembro': 'Member', 'Cargo': 'Rank', 'Poder': 'Power',
    'Semanal': 'Weekly', 'Hoy': 'Today', 'Matanzas': 'Kills',
    'Días off': 'Days off', 'Farm': 'Farm', 'Delta': 'Delta',
    'BAREMO SEMANAL — score + datos': 'WEEKLY SCORECARD — score + data',
    'Buscar:': 'Search:', 'Cargo:': 'Rank:', 'Todos': 'All',
    'Ocultar farms': 'Hide farms',
}

ABOUT_EN = (
    '⚔ lastz-companion  v%s\n\n'
    'Routine bot for Last Z: Survival Shooter. Automates\n'
    'daily tasks inside the game via Lua injection\n'
    '(Frida) — no macros, no clicks, no OCR.\n\n'
    'WHAT IT DOES (alone, while the game is open)\n'
    '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n'
    '🤝 Helps all allies (alliance points)\n'
    '🔧 Repairs finished queues + heals wounded (hospital)\n'
    '📬 Claims mail, gifts, radar, tasks, resources\n'
    '💬 Answers alliance / R4-R5 chats with local AI\n'
    '🔔 Windows notification + sound when you are attacked\n'
    '📊 Weekly VS ranking + member presence\n'
    '💾 Local database (SQLite) with all history\n\n'
    'Tabs\n'
    '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n'
    '📊 Status      bot health + your alliance/player\n'
    '👥 Activity   who is online and minutes played\n'
    '📈 Reports    weekly VS points per player\n'
    '📜 Logs       everything the bot does, live\n\n'
    'SETTINGS\n'
    '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n'
    '"Settings" button → chatbot, LLM, language,\n'
    'alerts and Ko-fi donation settings.\n\n'
    'DATA\n'
    '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n'
    'ranking/lastz.db  everything saves itself (SQLite)\n'
    'The watch restarts by itself if the game closes.\n\n'
    'Code: github.com/tremolgraterol/lastz-companion\n'
    'Fan project — no affiliation with the game.\n\n'
    '☕ If it helps you, you can buy me a coffee:\n'
    '   ko-fi.com/tr3w0l\n')


def lang():
    return _LANG


def reload_ui_lang(override=None):
    """Recarga el idioma activo de la UI en caliente ('es', 'en' o 'auto')."""
    global _LANG
    if override in ('es', 'en'):
        _LANG = override
    else:
        _LANG = _load_ui_lang()
    return _LANG


def _(s):
    """Traduce un literal en espanol al idioma de UI activo."""
    if _LANG == 'en':
        return EN.get(s, s)
    return s
