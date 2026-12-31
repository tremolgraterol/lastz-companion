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
    # --- Intel (Last Z Radar API aislada) ---
    '  🛰 Intel  ': '  🛰 Intel  ',
    'Intel — Last Z Radar API (privado, separado del bot)':
    'Intel — Last Z Radar API (private, separate from bot)',
    'API Key (lastzradar.com):': 'API Key (lastzradar.com):',
    'Probar cuota': 'Test quota',
    'Servidores vecinos (ej. 100-110):': 'Neighbor servers (e.g. 100-110):',
    'Solo local (config.local.json)': 'Local only (config.local.json)',
    'Ingresa tu API key primero (api.lastzradar.com).':
    'Enter your API key first (api.lastzradar.com).',
    'Probando API Last Z Radar...': 'Testing Last Z Radar API...',
    'Last Z Radar OK (%s) — %s/%s restantes hoy.':
    'Last Z Radar OK (%s) — %s/%s remaining today.',
    'Error Last Z Radar: %s': 'Last Z Radar error: %s',
    'Servidores:': 'Servers:',
    'Escanear servidores': 'Scan servers',
    'Detener': 'Stop',
    'Cuota': 'Quota',
    '🔑 API Key': '🔑 API Key',
    'Sin API key': 'No API key',
    'API key lista': 'API key ready',
    'Alianza (1 req):': 'Alliance (1 req):',
    'Buscar': 'Lookup',
    'Jugador (1 req):': 'Player (1 req):',
    'Exportar HTML': 'Export HTML',
    'Exportar CSV': 'Export CSV',
    'Ver servidor:': 'Filter server:',
    'Filtrar:': 'Filter:',
    'Doble clic en alianza -> Dossier + Escuadrones':
    'Double-click alliance -> Dossier + Squads',
    'Srv': 'Srv', 'Alianza': 'Alliance', 'Miemb.': 'Members',
    'Top Ballena': 'Top Whale', 'Líder': 'Leader', 'Caché': 'Cache',
    'Listo · API oficial Last Z Radar (separado del bot)':
    'Ready · Official Last Z Radar API (separate from bot)',
    'Sin datos en caché aún — configura tu API key gratuita y escanea servidores o busca una alianza (1 req).':
    'No cached data yet — set your free API key and scan servers or look up an alliance (1 req).',
    '%d alianzas en caché (%d servidores)':
    '%d cached alliances (%d servers)',
    'Consultando cuota en api.lastzradar.com...':
    'Checking quota on api.lastzradar.com...',
    'API OK · updates=%s · restantes=%s/%s (reset %s)':
    'API OK · updates=%s · remaining=%s/%s (resets %s)',
    'Error cuota: %s': 'Quota error: %s',
    'Indica uno o más servidores (ej: 100-110 o 101, 102).':
    'Enter one or more servers (e.g. 100-110 or 101, 102).',
    'Iniciando escaneo de %d servidor(es)...':
    'Starting scan of %d server(s)...',
    'Escaneo listo: %d nuevas · %d desde caché · %d errores':
    'Scan complete: %d fetched · %d cached · %d errors',
    ' · pausado por reserva de cuota (retoma mañana sin perder avance)':
    ' · paused at quota reserve (resume tomorrow without losing progress)',
    ' · detenido por el usuario': ' · stopped by user',
    'Error escaneando: %s': 'Scan error: %s',
    'Deteniendo escaneo...': 'Stopping scan...',
    'Buscar alianza': 'Lookup alliance',
    'Escribe un tag o nombre de alianza.': 'Enter an alliance tag or name.',
    'Buscando alianza "%s"...': 'Looking up alliance "%s"...',
    'Varios resultados — especifica el número de servidor.':
    'Multiple matches — specify the server number.',
    'Múltiples coincidencias para "%s"': 'Multiple matches for "%s"',
    'Coincidencias': 'Matches',
    'No se encontró la alianza "%s".': 'Alliance "%s" not found.',
    'Alianza [%s] %s (%s)': 'Alliance [%s] %s (%s)',
    'caché': 'cached',
    'Error buscando alianza: %s': 'Alliance lookup error: %s',
    'Buscar jugador': 'Lookup player',
    'Escribe un nombre exacto o UID.': 'Enter an exact name or UID.',
    'Buscando jugador "%s"...': 'Looking up player "%s"...',
    'Varios jugadores coinciden — pon el servidor.':
    'Multiple players match — specify the server.',
    'No se encontró el jugador "%s".': 'Player "%s" not found.',
    'Jugador cargado: %s': 'Player loaded: %s',
    'Error buscando jugador: %s': 'Player lookup error: %s',
    'No hay alianzas en tabla para exportar.': 'No alliances in table to export.',
    'Exportado CSV: %s': 'Exported CSV: %s',
    'No hay alianzas en caché para exportar.': 'No cached alliances to export.',
    'Informe HTML generado: %s': 'HTML report generated: %s',
    'Last Z Radar — API Key (privada)': 'Last Z Radar — API Key (private)',
    'Se guarda SOLO en config.local.json (privado, nunca en el repo).':
    'Saved ONLY in config.local.json (private, never committed).',
    'Servidores vecinos:': 'Neighbor servers:',
    'Pega tu API key primero.': 'Paste your API key first.',
    'Probando...': 'Testing...',
    'API key guardada en config.local.json.': 'API key saved to config.local.json.',
    'Obtener API key gratis ↗': 'Get free API key ↗',
    'Abrir dossier': 'Open dossier',
    'Copiar resumen': 'Copy summary',
    'Abrir en LastZRadar ↗': 'Open on LastZRadar ↗',
    'SvS del servidor #%d ↗': 'Server #%d SvS ↗',
    'Resumen de [%s] copiado al portapapeles.': '[%s] summary copied to clipboard.',
    'Poder: %s  |  Miembros: %d/%d  |  HQ30+: %d  |  HQ28+: %d  |  Matanzas: %s  |  Líder: %s':
    'Power: %s  |  Members: %d/%d  |  HQ30+: %d  |  HQ28+: %d  |  Kills: %s  |  Leader: %s',
    'Jugador': 'Player', 'Rango': 'Rank', 'Escuadrón #1': 'Squad #1',
    'Escudo': 'Shield', 'Coords / Visita': 'Coords / Visiting',
    'Cargando escuadrones del Top %d...': 'Loading Top %d squads...',
    'Top %d enriquecido (doble clic en un jugador para ver escuadrones).':
    'Top %d enriched (double-click any player to inspect squads).',
    'CSV guardado: %s': 'CSV saved: %s',
    'Cargando ficha y escuadrones (1 req)...': 'Loading profile & squads (1 req)...',
    'Enriquecer Top 5 (5 req)': 'Enrich Top 5 (5 req)',
    'Poder: %s (pico %s)  |  Matanzas: %s  |  Perdidas: %s  |  W/L: %s/%s  |  Escudo: %s%s':
    'Power: %s (peak %s)  |  Kills: %s  |  Lost: %s  |  W/L: %s/%s  |  Shield: %s%s',
    'Ejército': 'Army', 'Héroes': 'Heroes', 'Vehículo': 'Vehicle',
    'Tech': 'Tech', 'Edificios': 'Buildings',
    'Nombres anteriores: ': 'Previous names: ',
    'Escuadrones detectados (hasta 4):': 'Detected squads (up to 4):',
    'Sin escuadrones registrados en Last Z Radar para este comandante.\n':
    'No squads recorded on Last Z Radar for this commander.\n',
    'Cerrar': 'Close',
    'Escanear': 'Scan', '🔑 Key': '🔑 Key', '🌐 SvS': '🌐 SvS',
    '🌎 Estados': '🌎 States', '⚖ Comparar': '⚖ Compare',
    'Ver srv:': 'Server:',
    'Solo competitivas (≥1B / ≥25m)': 'Active only (≥1B / ≥25m)',
    'HQ: 30+·27-29·24-26·≤23': 'HQ: 30+·27-29·24-26·≤23',
    'HQ Ø/Mx': 'HQ Avg/Mx', 'Dist. HQ': 'HQ Dist', 'Top': 'Top', 'Radar': 'Radar',
    'Listo · Doble clic en alianza -> Dossier + Tropas + Coords · Clic derecho en servidor para escanear solo ese':
    'Ready · Double-click alliance -> Dossier + Troops + Coords · Right-click server card to scan just that server',
    'Sin servidores indexados aún — pulsa Escanear (o busca 1 alianza) para empezar.':
    'No indexed servers yet — click Scan (or look up 1 alliance) to begin.',
    '▶ Escanear solo servidor #%d': '▶ Scan server #%d only',
    '🌐 Ver Estado #%d (web) ↗': '🌐 State #%d (web) ↗',
    '🌐 SvS / Emparejamiento #%d ↗': '🌐 SvS / Matchups #%d ↗',
    '🗺 Mapa en vivo #%d ↗': '🗺 Live Map #%d ↗',
    '%d alianzas (%d srvs)': '%d alliances (%d srvs)',
    ' · %d pequeñas ocultas': ' · %d small hidden',
    'Catálogo global LastZRadar: %d servidores activos (#%d – #%d) · abierto en navegador':
    'LastZRadar global catalog: %d active servers (#%d – #%d) · opened in browser',
    'Confirmar escaneo de %d servidores': 'Confirm scanning %d servers',
    'Escanear %d servidores completos consume aprox. ~%d peticiones '
    '(te quedan ~%d hoy; se detendrá automáticamente al llegar a 25 de reserva).\n\n'
    'Consejo: para comparar 2 servidores específicos (ej. el tuyo y un rival), '
    'escribe solo esos 2 números o haz clic derecho en una tarjeta de servidor.\n\n'
    '¿Continuar con el escaneo de los %d servidores?':
    'Scanning %d full servers uses ~%d requests '
    '(~%d remaining today; auto-stops at 25 reserve).\n\n'
    'Tip: to compare 2 specific servers, enter just those 2 numbers '
    'or right-click a single server card.\n\n'
    'Continue scanning all %d servers?',
    '📍 Copiar Hive (%s)': '📍 Copy Hive (%s)',
    'Hive copiado: %s': 'Hive copied: %s',
    '🗺 Ver Hive en Mapa ↗': '🗺 View Hive on Map ↗',
    'Poder: %s  |  Miembros: %d/%d  |  Matanzas: %s  |  Líder: %s%s':
    'Power: %s  |  Members: %d/%d  |  Kills: %s  |  Leader: %s%s',
    'Distribución HQ (Prom %.1f · Máx %d):  %s':
    'HQ Breakdown (Avg %.1f · Max %d):  %s',
    'Esc. #1': 'Sq #1', 'Tropas / Facción (Esc. #1)': 'Troops / Faction (Sq #1)',
    'Coords / Mapa': 'Coords / Map',
    'sin escuadrones': 'no squads', '— (doble clic)': '— (double-click)',
    'Cargando tropas y escuadrones del Top %d...': 'Loading Top %d troops & squads...',
    'Top %d enriquecido (doble clic en un jugador para ver 4 escuadrones).':
    'Top %d enriched (double-click a player to inspect all 4 squads).',
    'Cargando ficha, tropas y escuadrones (1 req)...':
    'Loading profile, troops & squads (1 req)...',
    '🔍 Ver Ficha + Tropas / 4 Escuadrones': '🔍 Open Profile + Troops / 4 Squads',
    '📍 Copiar coords (%s)': '📍 Copy coords (%s)',
    '📍 Copiar con servidor (%s)': '📍 Copy with server (%s)',
    'Copiado: %s': 'Copied: %s',
    '🗺 Abrir ubicación en Mapa ↗': '🗺 Open location on Map ↗',
    '🌐 Perfil LastZRadar ↗': '🌐 LastZRadar Profile ↗',
    '🗺 Hive': '🗺 Hive',
    'Clic derecho en cualquier miembro -> copiar coordenadas para el juego o abrir en mapa · Doble clic -> ver tropas y 4 escuadrones.':
    'Right-click any member -> copy in-game coords or open map · Double-click -> inspect troops & all 4 squads.',
    'Escuadrones, Tipo de Tropas y Héroes (hasta 4):':
    'Squads, Troop Types & Heroes (up to 4):',
    '📍 Copiar %s': '📍 Copy %s', '🗺 Ver en Mapa ↗': '🗺 Open Map ↗',
    'Buscar jugador:': 'Search player:', 'Rango:': 'Rank:', 'HQ:': 'HQ:',
    'Mostrando %d / %d': 'Showing %d / %d',
    '🧾 Solicitudes': '🧾 Applies',
    '🧾 Solicitudes (%d)': '🧾 Applies (%d)',
    'Pre-screening de Solicitudes — Juego + Last Z Radar + Historial local':
    'Applicant Screening — Game + Last Z Radar + Local History',
    'Investigar solicitante (1 req):': 'Screen applicant (1 req):',
    'Estado': 'Status', 'Solicitante': 'Applicant',
    'Alianza previa': 'Prev. Alliance', 'Renames': 'Renames',
    'Ex-miembro': 'Ex-Member', 'Combate': 'Combat',
    'Expediente de cruce (Last Z Radar + Historial local lastz.db):':
    'Cross-reference Dossier (Last Z Radar + Local lastz.db history):',
    '⏳ Pendiente': '⏳ Pending', '🟢 Sólido': '🟢 Solid',
    '🟡 Revisar': '🟡 Review', '🔴 Alerta': '🔴 Alert',
    'SÍ (%s)': 'YES (%s)', 'Actual': 'Current', 'No': 'No',
    'Selecciona un solicitante o ingresa un nombre/UID arriba para investigar su perfil previo.\n':
    'Select an applicant or enter a name/UID above to screen their prior profile.\n',
    'Solicitante pendiente: %s (HQ%s · %s · UID %s)\n':
    'Pending applicant: %s (HQ%s · %s · UID %s)\n',
    'Pulsa "Verificar seleccionado (1 req)" o haz doble clic para cruzar con Last Z Radar + historial local.\n':
    'Click "Screen selected (1 req)" or double-click to cross-check Last Z Radar + local history.\n',
    'Sin alianza previa': 'No prior alliance',
    'Alianza previa: %s  |  Escuadrón #1: %s\n': 'Prev. Alliance: %s  |  Squad #1: %s\n',
    'Nombres anteriores: %s\n': 'Previous names: %s\n',
    'Historial local (lastz.db): %s · %s -> %s (%d cortes) · VS prom %s/día (%dd) · contrib máx %d\n':
    'Local history (lastz.db): %s · %s -> %s (%d snapshots) · VS avg %s/day (%dd) · max contrib %d\n',
    'EX-MIEMBRO': 'EX-MEMBER', 'MIEMBRO ACTUAL': 'CURRENT MEMBER',
    'Hallazgos / Alertas:\n': 'Findings / Alerts:\n',
    'sin lectura aún': 'no read yet',
    'Solicitudes pendientes en juego: %d (lectura: %s) · Modo 100%% solo-lectura (nunca acepta ni rechaza).':
    'Pending in-game applications: %d (last read: %s) · 100%% read-only (never accepts/rejects).',
    'Investigando %d solicitante(s)...': 'Screening %d applicant(s)...',
    'Verificado %d/%d': 'Screened %d/%d',
    'Investigar solicitante': 'Screen applicant',
    'Escribe el nombre exacto o UID del solicitante.': 'Enter exact player name or UID.',
    'Buscando e investigando "%s" (Radar + historial local)...':
    'Looking up & screening "%s" (Radar + local history)...',
    'Varios jugadores coinciden — indica el número de servidor.':
    'Multiple players match — specify the server number.',
    'Pre-screening completado para %s.': 'Screening completed for %s.',
    'Copiar informe': 'Copy report',
    'Primero verifica un solicitante para generar el informe.':
    'Screen an applicant first to generate the report.',
    'Informe R4/R5 copiado al portapapeles.': 'R4/R5 report copied to clipboard.',
    '🔍 Investigar perfil': '🔍 Screen profile',
    '↻ Recargar solicitudes': '↻ Reload applies',
    'Verificar seleccionado (1 req)': 'Screen selected (1 req)',
    'Verificar pendientes': 'Screen pending',
    '📋 Copiar informe R4/R5': '📋 Copy R4/R5 report',
    '🔍 Ficha + 4 Escuadrones': '🔍 Full Profile + 4 Squads',
    'Alianza:': 'Alliance:', 'Jugador:': 'Player:',
    '⚡ Competitivas': '⚡ Competitive',
    '⚡ Refrescando solo alianzas competitivas (ahorro ~82% cuota)...':
    '⚡ Refreshing competitive alliances only (~82% quota saved)...',
    '⚡ Competitivas listas: %d actualizadas · %d recientes en caché · %d errores':
    '⚡ Competitive refresh done: %d updated · %d fresh in cache · %d errors',
    ' · pausado por reserva de cuota': ' · paused at quota reserve',
    'Error refrescando competitivas: %s': 'Competitive refresh error: %s',
    'Escribe un tag, varios separados por coma (tag1,tag2) o un nombre.':
    'Enter a tag, comma-separated tags (tag1,tag2), or an alliance name.',
    'Buscando lote de tags en Srv #%s...': 'Looking up batch tags on Srv #%s...',
    'Lote listo: %d encontradas · %d errores': 'Batch complete: %d found · %d errors',
    'Error lote tags: %s': 'Batch tag error: %s',
    'Fuente: caché local de alianzas (0 cuota API — escuadrones/renames requieren 1 req API cuando haya cuota).\n':
    'Source: local alliance cache (0 API quota — squads/renames require 1 API req when quota is available).\n',
    'Cruce local 0 req para "%s" (caché + lastz.db)...':
    'Local 0-req cross-check for "%s" (cache + lastz.db)...',
    '🔍 Investigar (1 req)': '🔍 Screen (1 req)',
    '⚡ Solo caché (0 req)': '⚡ Cache only (0 req)',
    'Tu Srv': 'Your Srv',
    'Panel táctico de temporada · Datos en vivo + Intel + Rutina':
    'Seasonal tactical dashboard · Live data + Intel + Routine',
    'Progreso global': 'Global progress',
    'Completadas': 'Completed',
    'Prioridad': 'Priority',
    'En curso / Espera': 'In progress / Hold',
    'Bloqueadas': 'Locked',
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
    '📈 Reports    weekly tracking, deltas and VS\n'
    '🔬 Tech       private advisor for your 21 tech trees\n'
    '🛰 Intel      rival/server scouting (Last Z Radar API)\n'
    '              + read-only 3-way applicant screening\n'
    '📜 Logs       everything the bot does, live\n\n'
    'SETTINGS\n'
    '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n'
    '"Settings" button → chatbot, LLM, language,\n'
    'alerts, backups and private Intel API key.\n\n'
    'DATA\n'
    '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n'
    'ranking/lastz.db        local history (SQLite)\n'
    'ranking/intel_cache.db  separate Intel cache\n'
    'The watch restarts by itself if the game closes.\n\n'
    'Code: github.com/tremolgraterol/lastz-companion\n'
    'Fan project — no affiliation with the game.\n\n'
    '☕ If it helps you, you can support the project:\n'
    '   Ko-fi:       ko-fi.com/tr3w0l\n'
    '   PayPal:      paypal.me/jagmediaserv\n'
    '   Binance Pay: ID 229027053 (app.binance.com/uni-qr/FNRs2Xz9)\n')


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
