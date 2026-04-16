import discord
from discord.ext import commands
from discord import app_commands
import json
import os
import random
import re
import numpy as np
import matplotlib.pyplot as plt
import io
from datetime import datetime

# ==================== CONFIGURACIÓN DEL TOKEN SEGURO ====================
# El token se lee de una variable de entorno (NUNCA lo pongas directamente en el código)
TOKEN = os.getenv('DISCORD_TOKEN')

# Verificar que el token existe
if not TOKEN:
    print("❌ ERROR CRÍTICO: No se encontró el token de Discord")
    print("❌ Asegúrate de configurar la variable de entorno DISCORD_TOKEN")
    print("❌ El bot no puede iniciar sin un token válido")
    exit(1)

# ==================== CONFIGURACIÓN DEL BOT ====================
intents = discord.Intents.default()
intents.message_content = True
intents.messages = True

bot = commands.Bot(command_prefix='!', intents=intents, help_command=None)

# ==================== CONFIGURACIÓN ====================
STAT_EMOJIS = {
    "Fuerza": "💪", "Constitucion": "🛡️", "Constitución": "🛡️",
    "Velocidad": "⚡", "Destreza": "🏹", "Combate cuerpo a cuerpo": "⚔️",
    "Habilidades": "🧠", "Uso de energia": "🔋", "Uso de Energía": "🔋",
    "Inteligencia": "🧪", "Sabiduria": "📖", "Sabiduría": "📖",
    "Carisma": "😊", "Percepción": "👁️"
}

# Estadísticas predefinidas sugeridas
PREDEFINED_STATS = [
    "Fuerza", "Constitución", "Velocidad", "Destreza", 
    "Inteligencia", "Sabiduría", "Carisma", "Percepción",
    "Combate cuerpo a cuerpo", "Habilidades", "Uso de energía"
]

# Habilidades predefinidas sugeridas
PREDEFINED_SKILLS = [
    "Sigilo", "Supervivencia", "Medicina", "Persuasión", 
    "Intimidación", "Atletismo", "Percepción", "Engaño",
    "Arcano", "Historia", "Investigación", "Naturaleza",
    "Religión", "Juego de manos", "Interpretación"
]

# Rangos de curación RCT
RCT_RANKS = {
    "D": {"valor": 5, "emoji": "🩹"},
    "C": {"valor": 10, "emoji": "🏥"},
    "B": {"valor": 20, "emoji": "💊"},
    "A": {"valor": 35, "emoji": "🌟"},
    "S": {"valor": 50, "emoji": "✨"},
    "SS": {"valor": 75, "emoji": "💫"}
}

# ==================== FUNCIONES DE DATOS ====================
def load_data():
    if os.path.exists('characters.json'):
        with open('characters.json', 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_data():
    with open('characters.json', 'w', encoding='utf-8') as f:
        json.dump(characters, f, indent=4, ensure_ascii=False)

characters = load_data()
active_ficha = {}

def get_user_data(user_id):
    uid = str(user_id)
    if uid not in characters:
        characters[uid] = {"active": None, "fichas": {}}
    elif "fichas" not in characters[uid]:
        characters[uid]["fichas"] = {}
    return characters[uid]

def get_active_char(ctx):
    uid = str(ctx.author.id)
    user_data = get_user_data(uid)
    active_name = active_ficha.get(uid) or user_data.get("active")
    if not active_name or active_name not in user_data.get("fichas", {}):
        return None
    return user_data["fichas"][active_name]

def save_active(ctx, nombre):
    uid = str(ctx.author.id)
    active_ficha[uid] = nombre
    get_user_data(uid)["active"] = nombre
    save_data()

def get_total_weight(char):
    return sum(item.get("qty", 1) * item.get("weight_per", 0) for item in char.get("items", []))

def roll_complex_dice(expresion):
    """
    Maneja dados complejos como: 2d20+5d6+3d100+10
    Soporta múltiples grupos de dados y bonificadores al final
    """
    try:
        expresion = expresion.replace(" ", "").lower()
        
        # Patrón para encontrar todos los grupos de dados
        dice_pattern = r'(\d+)d(\d+)'
        dice_groups = re.findall(dice_pattern, expresion)
        
        if not dice_groups:
            return "❌ No se encontraron dados válidos. Usa formato como: `2d20+5d6+3d100+10`"
        
        # Encontrar bonificador
        bonus_pattern = r'([+-]\d+)$'
        bonus_match = re.search(bonus_pattern, expresion)
        bonus = int(bonus_match.group(1)) if bonus_match else 0
        
        # Buscar bonificadores en medio
        all_numbers = re.findall(r'([+-]?\d+)', expresion)
        number_bonus = 0
        for num in all_numbers:
            is_dice_part = False
            for dice in dice_groups:
                if str(abs(int(num))) in dice or num.lstrip('+-') in dice:
                    is_dice_part = True
                    break
            if not is_dice_part and num != '0':
                number_bonus += int(num)
        
        total_bonus = bonus + number_bonus
        
        # Realizar todas las tiradas
        all_rolls = []
        total_sum = 0
        roll_details = []
        
        for num_dice, dice_sides in dice_groups:
            num = int(num_dice)
            sides = int(dice_sides)
            rolls = [random.randint(1, sides) for _ in range(num)]
            roll_sum = sum(rolls)
            all_rolls.extend(rolls)
            total_sum += roll_sum
            roll_details.append(f"{num}d{sides}: {rolls} = **{roll_sum}**")
        
        total_sum += total_bonus
        
        result_msg = f"🎲 **{expresion}**\n\n"
        result_msg += "\n".join(roll_details)
        if total_bonus != 0:
            result_msg += f"\nBonificador: {'+' if total_bonus > 0 else ''}{total_bonus}"
        result_msg += f"\n\n**Total: {total_sum}**"
        
        if len(all_rolls) <= 30:
            result_msg += f"\n\nDados individuales: {all_rolls}"
        
        return result_msg
        
    except Exception as e:
        return f"❌ Error al procesar la tirada: {str(e)}"

def generate_radar_chart(stats):
    if not stats or len(stats) < 3:
        return None
    try:
        categories = list(stats.keys())
        values = list(stats.values())
        N = len(categories)
        angles = np.linspace(0, 2 * np.pi, N, endpoint=False).tolist()
        values += [values[0]]
        angles += [angles[0]]

        fig, ax = plt.subplots(figsize=(9, 9), subplot_kw=dict(polar=True), facecolor='#2f3136')
        ax.plot(angles, values, 'o-', linewidth=2.5, color='#00ff88')
        ax.fill(angles, values, alpha=0.3, color='#00ff88')
        ax.set_thetagrids(np.degrees(angles[:-1]), categories, fontsize=11, color='white')
        ax.set_ylim(0, max(20, max(values) * 1.15))
        ax.set_title('📊 Diagrama de Telaraña - Estadísticas', pad=25, fontsize=15, color='#00ff88', fontweight='bold')
        ax.grid(True, color='#555555', linestyle='--', alpha=0.6)
        ax.set_facecolor('#2f3136')

        buf = io.BytesIO()
        plt.savefig(buf, format='png', bbox_inches='tight', dpi=160, facecolor='#2f3136')
        buf.seek(0)
        plt.close(fig)
        return buf
    except:
        return None

def create_hp_embed(char, titulo, color, cambio_hp, tipo="daño"):
    """Crea un embed detallado para mostrar cambios de HP"""
    health = char.get("health", {"current": 100, "max": 100})
    current_hp = health.get("current", health.get("max", 100))
    max_hp = health.get("max", 100)
    
    hp_percentage = (current_hp / max_hp) * 100 if max_hp > 0 else 0
    
    hp_bar_length = 20
    filled = int(hp_bar_length * hp_percentage / 100)
    empty = hp_bar_length - filled
    
    if hp_percentage >= 70:
        bar_color = "🟩"
    elif hp_percentage >= 40:
        bar_color = "🟨"
    elif hp_percentage >= 15:
        bar_color = "🟧"
    else:
        bar_color = "🟥"
    
    hp_bar = f"{bar_color} `{'█' * filled}{'░' * empty}` {bar_color}"
    
    if current_hp <= 0:
        estado = "💀 **MUERTO** 💀"
    elif hp_percentage <= 25:
        estado = "⚠️ **ESTADO CRÍTICO** ⚠️"
    elif hp_percentage <= 50:
        estado = "⚠️ **HERIDO** ⚠️"
    elif hp_percentage <= 75:
        estado = "📊 **MAGULLADO** 📊"
    else:
        estado = "✅ **SALUDABLE** ✅"
    
    embed = discord.Embed(
        title=titulo,
        description=f"**{char['name']}**",
        color=color
    )
    
    if tipo == "daño":
        embed.add_field(name="💔 Daño recibido", value=f"`-{abs(cambio_hp)} PV`", inline=True)
    elif tipo == "curación":
        embed.add_field(name="💚 Vida recuperada", value=f"`+{cambio_hp} PV`", inline=True)
    
    embed.add_field(name="❤️ Salud actual", value=f"**{current_hp}/{max_hp} PV**", inline=True)
    embed.add_field(name="📊 Porcentaje", value=f"**{hp_percentage:.1f}%**", inline=True)
    embed.add_field(name="📈 Barra de vida", value=hp_bar, inline=False)
    embed.add_field(name="🏥 Estado", value=estado, inline=False)
    
    rct_rank = health.get("rct_rank")
    if rct_rank and rct_rank in RCT_RANKS:
        rct_info = RCT_RANKS[rct_rank]
        embed.set_footer(text=f"Rango RCT: {rct_rank} {rct_info['emoji']} | Cura base: {rct_info['valor']} PV")
    
    return embed

# ==================== EVENTO ON_READY ====================
@bot.event
async def on_ready():
    print(f'✅ Bot listo como {bot.user}')
    print(f'✅ Conectado a Discord correctamente')
    try:
        synced = await bot.tree.sync()
        print(f"✅ Se sincronizaron {len(synced)} comandos slash correctamente.")
    except Exception as e:
        print(f"⚠️ Error al sincronizar slash commands: {e}")

# ==================== COMANDOS DE GESTIÓN DE FICHAS ====================

@bot.hybrid_command(name="crear_ficha", description="Crea una nueva ficha de personaje")
@app_commands.describe(nombre="Nombre del personaje")
async def crear_ficha(ctx, nombre: str):
    uid = str(ctx.author.id)
    user_data = get_user_data(uid)
    if nombre in user_data["fichas"]:
        return await ctx.send(f"❌ Ya tienes una ficha llamada **{nombre}**.")
    
    user_data["fichas"][nombre] = {
        "name": nombre,
        "level": 1,
        "xp": 0,
        "xp_required": 100,
        "stats": {},
        "skills": {},
        "items": [],
        "fame": 0,
        "quests": [],
        "appearance": "Sin descripción",
        "image_url": None,
        "dice_expression": "1d20",
        "dice_bonus": 0,
        "dice_extra_bonus": {},
        "pet": {"name": "Sin mascota", "image_url": None, "skills": []},
        "clan": "Sin clan",
        "clan_image": None,
        "poderes": [],
        "pensamientos": [],
        "health": {"current": 100, "max": 100, "rct_rank": None}
    }
    save_active(ctx, nombre)
    await ctx.send(f"✅ ¡Ficha **{nombre}** creada y activada!")

@bot.hybrid_command(name="mis_fichas", description="Muestra todas tus fichas creadas")
async def mis_fichas(ctx):
    uid = str(ctx.author.id)
    user_data = get_user_data(uid)
    fichas = user_data.get("fichas", {})
    active_name = active_ficha.get(uid) or user_data.get("active")
    
    if not fichas:
        return await ctx.send("❌ No tienes ninguna ficha creada. Usa `/crear_ficha` para crear una.")
    
    embed = discord.Embed(
        title=f"📋 Fichas de {ctx.author.display_name}",
        description=f"Tienes **{len(fichas)}** ficha(s) creada(s):",
        color=0x00ff88
    )
    
    for nombre, char in fichas.items():
        if nombre == active_name:
            estado = "✅ **ACTIVA**"
            emoji = "🟢"
        else:
            estado = "⚪ Inactiva"
            emoji = "📄"
        
        nivel = char.get("level", 1)
        xp = char.get("xp", 0)
        xp_req = char.get("xp_required", 100)
        clan = char.get("clan", "Sin clan")
        
        health = char.get("health", {"current": 100, "max": 100})
        hp_porcentaje = (health["current"] / health["max"]) * 100 if health["max"] > 0 else 0
        
        embed.add_field(
            name=f"{emoji} **{nombre}**",
            value=f"└ {estado}\n└ Nivel: {nivel} | XP: {xp}/{xp_req}\n└ Clan: {clan}\n└ ❤️ HP: {health['current']}/{health['max']} ({hp_porcentaje:.0f}%)",
            inline=False
        )
    
    embed.set_footer(text="Usa /cambiar_ficha <nombre> para cambiar de ficha activa")
    await ctx.send(embed=embed)

@bot.hybrid_command(name="cambiar_ficha", description="Cambia a otra ficha creada")
@app_commands.describe(nombre="Nombre de la ficha a activar")
async def cambiar_ficha(ctx, nombre: str):
    uid = str(ctx.author.id)
    user_data = get_user_data(uid)
    fichas = user_data.get("fichas", {})
    
    if nombre not in fichas:
        if fichas:
            lista = ", ".join(fichas.keys())
            return await ctx.send(f"❌ No existe la ficha **{nombre}**. Tus fichas: {lista}")
        else:
            return await ctx.send("❌ No tienes ninguna ficha creada. Usa `/crear_ficha` para crear una.")
    
    save_active(ctx, nombre)
    
    char = fichas[nombre]
    embed = discord.Embed(
        title="✅ Ficha cambiada",
        description=f"Ahora tienes activa la ficha: **{nombre}**",
        color=0x00ff88
    )
    embed.add_field(name="Nivel", value=char.get("level", 1), inline=True)
    embed.add_field(name="Clan", value=char.get("clan", "Sin clan"), inline=True)
    embed.add_field(name="XP", value=f"{char.get('xp', 0)}/{char.get('xp_required', 100)}", inline=True)
    
    health = char.get("health", {"current": 100, "max": 100})
    embed.add_field(name="❤️ HP", value=f"{health['current']}/{health['max']}", inline=True)
    
    if char.get("image_url"):
        embed.set_thumbnail(url=char["image_url"])
    
    await ctx.send(embed=embed)

@bot.hybrid_command(name="set_nombre_ficha", description="Cambia el nombre de la ficha activa")
@app_commands.describe(nuevo_nombre="Nuevo nombre del personaje")
async def set_nombre_ficha(ctx, nuevo_nombre: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    
    viejo_nombre = char["name"]
    char["name"] = nuevo_nombre
    
    uid = str(ctx.author.id)
    active_ficha[uid] = nuevo_nombre
    user_data = get_user_data(uid)
    user_data["active"] = nuevo_nombre
    
    user_data["fichas"][nuevo_nombre] = user_data["fichas"].pop(viejo_nombre)
    
    save_data()
    await ctx.send(f"✅ Nombre cambiado de **{viejo_nombre}** a **{nuevo_nombre}**")

@bot.hybrid_command(name="set_dado_complejo", description="Configura el dado del personaje (ej: 2d20+5d6+3d100+5)")
@app_commands.describe(expresion="Expresión completa del dado (ej: 2d20+5d6+3d100+5)")
async def set_dado_complejo(ctx, expresion: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    
    dice_pattern = r'\d+d\d+'
    if not re.search(dice_pattern, expresion):
        return await ctx.send("❌ Formato inválido. Debe incluir al menos un dado. Ejemplo: `2d20+5d6+3d100+5`")
    
    char["dice_expression"] = expresion
    save_data()
    await ctx.send(f"✅ Dado del personaje configurado a: **{expresion}**")

@bot.hybrid_command(name="ver_dado", description="Muestra la expresión actual del dado del personaje")
async def ver_dado(ctx):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    
    dice_exp = char.get("dice_expression", "1d20")
    dice_bonus = char.get("dice_bonus", 0)
    extra_bonus = sum(char.get("dice_extra_bonus", {}).values())
    total_bonus = dice_bonus + extra_bonus
    
    embed = discord.Embed(
        title="🎲 Configuración de Dados",
        description=f"**{char['name']}**",
        color=0x00ff88
    )
    embed.add_field(name="Expresión base", value=f"`{dice_exp}`", inline=False)
    embed.add_field(name="Bono fijo", value=f"{dice_bonus:+d}", inline=True)
    embed.add_field(name="Bonos adicionales", value=f"{extra_bonus:+d}", inline=True)
    embed.add_field(name="Total con bonos", value=f"`{dice_exp}{total_bonus:+d}`", inline=False)
    
    if char.get("dice_extra_bonus"):
        bonus_list = "\n".join([f"• {k}: {v:+d}" for k, v in char["dice_extra_bonus"].items()])
        embed.add_field(name="Bonificadores detallados", value=bonus_list, inline=False)
    
    await ctx.send(embed=embed)

@bot.hybrid_command(name="set_imagen", description="Sube imagen del personaje (adjunta una imagen)")
async def set_imagen(ctx):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    if not ctx.message.attachments:
        return await ctx.send("❌ Debes adjuntar una imagen al mensaje.")
    attachment = ctx.message.attachments[0]
    if not attachment.content_type.startswith('image/'):
        return await ctx.send("❌ Solo se permiten imágenes.")
    char["image_url"] = attachment.url
    save_data()
    await ctx.send("✅ Imagen del personaje guardada correctamente.")

@bot.hybrid_command(name="set_clan", description="Establece el clan")
@app_commands.describe(nombre="Nombre del clan")
async def set_clan(ctx, *, nombre: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    char["clan"] = nombre
    save_data()
    await ctx.send(f"🏷️ Clan cambiado a: **{nombre}**")

@bot.hybrid_command(name="set_apariencia", description="Establece la descripción de la apariencia")
@app_commands.describe(descripcion="Descripción de la apariencia")
async def set_apariencia(ctx, *, descripcion: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    char["appearance"] = descripcion
    save_data()
    await ctx.send("✅ Apariencia actualizada.")

# ==================== COMANDOS DE ESTADÍSTICAS Y HABILIDADES ====================

@bot.hybrid_command(name="list_stats", description="Muestra las estadísticas sugeridas que puedes poner")
async def list_stats(ctx):
    embed = discord.Embed(
        title="📊 Estadísticas Sugeridas",
        description="Estas son algunas estadísticas que puedes usar:",
        color=0x00ff88
    )
    
    stats_list = "\n".join([f"{STAT_EMOJIS.get(s, '📊')} **{s}**" for s in PREDEFINED_STATS])
    embed.add_field(name="Estadísticas Disponibles", value=stats_list, inline=False)
    embed.add_field(name="💡 Nota", value="Puedes crear tus propias estadísticas personalizadas usando `/set_stat`", inline=False)
    
    await ctx.send(embed=embed)

@bot.hybrid_command(name="list_skills", description="Muestra las habilidades sugeridas que puedes poner")
async def list_skills(ctx):
    embed = discord.Embed(
        title="🧠 Habilidades Sugeridas",
        description="Estas son algunas habilidades que puedes usar:",
        color=0x00ff88
    )
    
    skills_list = "\n".join([f"• **{s}**" for s in PREDEFINED_SKILLS])
    embed.add_field(name="Habilidades Disponibles", value=skills_list, inline=False)
    embed.add_field(name="💡 Nota", value="Puedes crear tus propias habilidades personalizadas usando `/set_skill`", inline=False)
    
    await ctx.send(embed=embed)

@bot.hybrid_command(name="set_stat", description="Establece una estadística")
@app_commands.describe(stat="Nombre de la estadística", valor="Valor numérico")
async def set_stat(ctx, stat: str, valor: int):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    char["stats"][stat.capitalize()] = valor
    save_data()
    await ctx.send(f"✅ **{stat.capitalize()}** = {valor}")

@bot.hybrid_command(name="remove_stat", description="Elimina una estadística")
@app_commands.describe(stat="Nombre de la estadística a eliminar")
async def remove_stat(ctx, stat: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    stat_cap = stat.capitalize()
    if stat_cap in char.get("stats", {}):
        del char["stats"][stat_cap]
        save_data()
        await ctx.send(f"✅ Estadística **{stat_cap}** eliminada.")
    else:
        await ctx.send(f"❌ No se encontró la estadística **{stat_cap}**.")

@bot.hybrid_command(name="set_skill", description="Establece una habilidad")
@app_commands.describe(habilidad="Nombre de la habilidad", valor="Valor numérico (ej: 1-100)")
async def set_skill(ctx, habilidad: str, valor: int):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    char["skills"][habilidad.capitalize()] = valor
    save_data()
    await ctx.send(f"✅ Habilidad **{habilidad.capitalize()}** = {valor}%")

@bot.hybrid_command(name="remove_skill", description="Elimina una habilidad")
@app_commands.describe(habilidad="Nombre de la habilidad a eliminar")
async def remove_skill(ctx, habilidad: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    hab_cap = habilidad.capitalize()
    if hab_cap in char.get("skills", {}):
        del char["skills"][hab_cap]
        save_data()
        await ctx.send(f"✅ Habilidad **{hab_cap}** eliminada.")
    else:
        await ctx.send(f"❌ No se encontró la habilidad **{hab_cap}**.")

@bot.hybrid_command(name="add_poder", description="Añade un poder (máx 4)")
@app_commands.describe(poder="Nombre del poder")
async def add_poder(ctx, poder: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    if len(char.get("poderes", [])) >= 4:
        return await ctx.send("❌ Solo puedes tener máximo 4 poderes.")
    char.setdefault("poderes", []).append(poder)
    save_data()
    await ctx.send(f"🔮 Poder añadido: **{poder}**")

@bot.hybrid_command(name="remove_poder", description="Elimina un poder")
@app_commands.describe(poder="Nombre del poder a eliminar")
async def remove_poder(ctx, *, poder: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    poderes = char.setdefault("poderes", [])
    if poder in poderes:
        poderes.remove(poder)
        save_data()
        await ctx.send(f"✅ Poder **{poder}** eliminado.")
    else:
        await ctx.send(f"❌ No se encontró el poder **{poder}**.")

@bot.hybrid_command(name="add_pensamiento", description="Añade un pensamiento (máx 5)")
@app_commands.describe(pensamiento="Tu pensamiento")
async def add_pensamiento(ctx, *, pensamiento: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    if len(char.get("pensamientos", [])) >= 5:
        return await ctx.send("❌ Solo puedes tener máximo 5 pensamientos.")
    char.setdefault("pensamientos", []).append(pensamiento)
    save_data()
    await ctx.send(f"💭 Pensamiento añadido: \"{pensamiento}\"")

@bot.hybrid_command(name="remove_pensamiento", description="Elimina un pensamiento")
@app_commands.describe(pensamiento="Pensamiento a eliminar")
async def remove_pensamiento(ctx, *, pensamiento: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    pensamientos = char.setdefault("pensamientos", [])
    if pensamiento in pensamientos:
        pensamientos.remove(pensamiento)
        save_data()
        await ctx.send(f"✅ Pensamiento eliminado.")
    else:
        await ctx.send(f"❌ No se encontró ese pensamiento.")

@bot.hybrid_command(name="clear_pensamientos", description="Elimina todos los pensamientos")
async def clear_pensamientos(ctx):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    char["pensamientos"] = []
    save_data()
    await ctx.send("✅ Todos los pensamientos han sido eliminados.")

# ==================== COMANDOS DE SALUD Y CURACIÓN ====================

@bot.hybrid_command(name="ver_hp", description="Muestra la salud actual del personaje")
async def ver_hp(ctx):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    
    embed = create_hp_embed(char, "📊 Estado de Salud", 0x00ff88, 0, "info")
    await ctx.send(embed=embed)

@bot.hybrid_command(name="damage", description="Aplica daño al personaje (muestra cuadro detallado)")
@app_commands.describe(cantidad="Cantidad de daño")
async def damage(ctx, cantidad: int):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    
    if cantidad <= 0:
        return await ctx.send("❌ El daño debe ser un número positivo.")
    
    health = char.setdefault("health", {"current": 100, "max": 100, "rct_rank": None})
    current_hp = health.get("current", health.get("max", 100))
    new_hp = max(current_hp - cantidad, 0)
    daño_real = current_hp - new_hp
    health["current"] = new_hp
    
    save_data()
    
    if new_hp == 0:
        titulo = "💀 ¡MUERTE! 💀"
        color = 0x000000
    else:
        titulo = "⚔️ ¡DAÑO RECIBIDO! ⚔️"
        color = 0xFF0000
    
    embed = create_hp_embed(char, titulo, color, daño_real, "daño")
    
    if new_hp == 0:
        embed.description = f"**{char['name']}** ha caído en combate... 💀"
    elif daño_real >= 50:
        embed.description = f"**{char['name']}** recibe un **golpe devastador** de {daño_real} PV! 💥"
    elif daño_real >= 25:
        embed.description = f"**{char['name']}** recibe un **golpe fuerte** de {daño_real} PV! ⚡"
    else:
        embed.description = f"**{char['name']}** recibe {daño_real} PV de daño. 💢"
    
    await ctx.send(embed=embed)

@bot.hybrid_command(name="curar", description="Cura al personaje usando su rango RCT (muestra cuadro detallado)")
async def curar(ctx):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    
    health = char.setdefault("health", {"current": 100, "max": 100, "rct_rank": None})
    rct_rank = health.get("rct_rank")
    
    if not rct_rank or rct_rank not in RCT_RANKS:
        return await ctx.send("❌ No tienes un rango RCT establecido. Usa `/rct` primero.")
    
    cura_base = RCT_RANKS[rct_rank]["valor"]
    emoji = RCT_RANKS[rct_rank]["emoji"]
    
    nivel = char.get("level", 1)
    cura_total = cura_base + (nivel // 5)
    
    current_hp = health.get("current", health.get("max", 100))
    max_hp = health.get("max", 100)
    new_hp = min(current_hp + cura_total, max_hp)
    curado_real = new_hp - current_hp
    
    health["current"] = new_hp
    
    save_data()
    
    embed = create_hp_embed(char, f"{emoji} ¡CURACIÓN RCT {rct_rank}! {emoji}", 0x00ff88, curado_real, "curación")
    embed.description = f"**{char['name']}** ha sido curado con poder RCT {rct_rank}! ✨"
    
    await ctx.send(embed=embed)

@bot.hybrid_command(name="dañar_a", description="Inflige daño a otro personaje (muestra cuadro detallado)")
@app_commands.describe(usuario="Usuario a dañar", cantidad="Cantidad de daño")
async def dañar_a(ctx, usuario: discord.User, cantidad: int):
    if cantidad <= 0:
        return await ctx.send("❌ El daño debe ser un número positivo.")
    
    uid = str(usuario.id)
    user_data = get_user_data(uid)
    fichas = user_data.get("fichas", {})
    active_name = user_data.get("active")
    
    if not active_name or active_name not in fichas:
        return await ctx.send(f"❌ **{usuario.display_name}** no tiene una ficha activa.")
    
    char = fichas[active_name]
    health = char.setdefault("health", {"current": 100, "max": 100, "rct_rank": None})
    current_hp = health.get("current", health.get("max", 100))
    new_hp = max(current_hp - cantidad, 0)
    daño_real = current_hp - new_hp
    health["current"] = new_hp
    
    save_data()
    
    if new_hp == 0:
        titulo = "💀 ¡MUERTE! 💀"
        color = 0x000000
    else:
        titulo = "⚔️ ¡DAÑO INFLIGIDO! ⚔️"
        color = 0xFF0000
    
    embed = create_hp_embed(char, titulo, color, daño_real, "daño")
    
    embed.description = f"**{ctx.author.display_name}** inflige {daño_real} PV de daño a **{usuario.display_name}**! ⚔️"
    
    if new_hp == 0:
        embed.description += f"\n\n💀 **{char['name']}** ha sido derrotado por **{ctx.author.display_name}**! 💀"
    
    await ctx.send(embed=embed)

@bot.hybrid_command(name="curar_a", description="Cura a otro personaje (muestra cuadro detallado)")
@app_commands.describe(usuario="Usuario a curar")
async def curar_a(ctx, usuario: discord.User):
    uid = str(usuario.id)
    user_data = get_user_data(uid)
    fichas = user_data.get("fichas", {})
    active_name = user_data.get("active")
    
    if not active_name or active_name not in fichas:
        return await ctx.send(f"❌ **{usuario.display_name}** no tiene una ficha activa.")
    
    char = fichas[active_name]
    health = char.setdefault("health", {"current": 100, "max": 100, "rct_rank": None})
    rct_rank = health.get("rct_rank")
    
    if not rct_rank or rct_rank not in RCT_RANKS:
        return await ctx.send(f"❌ **{usuario.display_name}** no tiene un rango RCT establecido.")
    
    cura_base = RCT_RANKS[rct_rank]["valor"]
    emoji = RCT_RANKS[rct_rank]["emoji"]
    
    nivel = char.get("level", 1)
    cura_total = cura_base + (nivel // 5)
    
    current_hp = health.get("current", health.get("max", 100))
    max_hp = health.get("max", 100)
    new_hp = min(current_hp + cura_total, max_hp)
    curado_real = new_hp - current_hp
    
    health["current"] = new_hp
    
    save_data()
    
    embed = create_hp_embed(char, f"{emoji} ¡CURACIÓN ADMINISTRADA! {emoji}", 0x00ff88, curado_real, "curación")
    embed.description = f"**{ctx.author.display_name}** ha curado a **{usuario.display_name}** con poder RCT {rct_rank}! ✨"
    
    await ctx.send(embed=embed)

@bot.hybrid_command(name="rct", description="Establece el rango RCT del personaje (D/C/B/A/S/SS)")
@app_commands.describe(rango="Rango de curación: D, C, B, A, S, SS")
async def set_rct(ctx, rango: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    
    rango = rango.upper()
    if rango not in RCT_RANKS:
        rangos_disponibles = ", ".join(RCT_RANKS.keys())
        return await ctx.send(f"❌ Rango inválido. Usa: {rangos_disponibles}")
    
    char.setdefault("health", {})["rct_rank"] = rango
    save_data()
    
    rank_info = RCT_RANKS[rango]
    
    embed = discord.Embed(
        title=f"{rank_info['emoji']} RCT {rango} Establecido",
        description=f"**{char['name']}** ahora tiene rango de curación **{rango}**",
        color=0x00ff88
    )
    embed.add_field(name="Curación base", value=f"{rank_info['valor']} PV", inline=True)
    embed.add_field(name="Bono por nivel", value="+1 cada 5 niveles", inline=True)
    embed.add_field(name="Ejemplo nivel 1", value=f"{rank_info['valor']} PV", inline=True)
    
    await ctx.send(embed=embed)

@bot.hybrid_command(name="set_max_hp", description="Establece los PV máximos del personaje")
@app_commands.describe(cantidad="Cantidad de PV máximos")
async def set_max_hp(ctx, cantidad: int):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    
    if cantidad <= 0:
        return await ctx.send("❌ Los PV máximos deben ser un número positivo.")
    
    char.setdefault("health", {})["max"] = cantidad
    if "current" not in char["health"]:
        char["health"]["current"] = cantidad
    elif char["health"]["current"] > cantidad:
        char["health"]["current"] = cantidad
    
    save_data()
    
    embed = discord.Embed(
        title="❤️ PV Máximos Actualizados",
        description=f"**{char['name']}** ahora tiene un máximo de **{cantidad}** PV",
        color=0x00ff88
    )
    embed.add_field(name="PV Actuales", value=f"{char['health']['current']}/{cantidad}", inline=True)
    
    await ctx.send(embed=embed)

# ==================== COMANDOS DE MASCOTA ====================

@bot.hybrid_command(name="set_mascota", description="Configura la mascota del personaje")
@app_commands.describe(
    nombre="Nombre de la mascota",
    habilidades="Habilidades separadas por coma (opcional)"
)
async def set_mascota(ctx, nombre: str, habilidades: str = None):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")

    pet = char.setdefault("pet", {})
    pet["name"] = nombre

    if habilidades:
        pet["skills"] = [h.strip() for h in habilidades.split(",") if h.strip()]
    else:
        pet["skills"] = pet.get("skills", [])

    if ctx.message.attachments:
        attachment = ctx.message.attachments[0]
        if attachment.content_type.startswith('image/'):
            pet["image_url"] = attachment.url
            await ctx.send(f"✅ Mascota **{nombre}** configurada con imagen.")
        else:
            await ctx.send(f"✅ Mascota **{nombre}** configurada (sin imagen válida).")
    else:
        await ctx.send(f"✅ Mascota **{nombre}** configurada.")

    save_data()

@bot.hybrid_command(name="set_nombre_mascota", description="Cambia el nombre de la mascota")
@app_commands.describe(nombre="Nuevo nombre de la mascota")
async def set_nombre_mascota(ctx, nombre: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    
    pet = char.setdefault("pet", {"name": "Sin mascota", "image_url": None, "skills": []})
    pet["name"] = nombre
    save_data()
    await ctx.send(f"🐾 Mascota renombrada a: **{nombre}**")

@bot.hybrid_command(name="set_imagen_mascota", description="Sube imagen de la mascota (adjunta una imagen)")
async def set_imagen_mascota(ctx):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    if not ctx.message.attachments:
        return await ctx.send("❌ Debes adjuntar una imagen al mensaje.")
    
    attachment = ctx.message.attachments[0]
    if not attachment.content_type.startswith('image/'):
        return await ctx.send("❌ Solo se permiten imágenes.")
    
    pet = char.setdefault("pet", {"name": "Sin mascota", "image_url": None, "skills": []})
    pet["image_url"] = attachment.url
    save_data()
    await ctx.send("✅ Imagen de la mascota guardada correctamente.")

# ==================== COMANDOS DE PROGRESO E INVENTARIO ====================

@bot.hybrid_command(name="add_xp", description="Añade experiencia al personaje")
@app_commands.describe(cantidad="Cantidad de XP")
async def add_xp(ctx, cantidad: int):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    char["xp"] = char.get("xp", 0) + cantidad
    leveled_up = False
    while char["xp"] >= char.get("xp_required", 100):
        char["xp"] -= char["xp_required"]
        char["level"] = char.get("level", 1) + 1
        char["xp_required"] = char["level"] * 100
        leveled_up = True
    save_data()
    if leveled_up:
        embed = discord.Embed(
            title="🎉 ¡SUBIDA DE NIVEL! 🎉",
            description=f"**{char['name']}** ha subido al nivel **{char['level']}**",
            color=0xFFD700
        )
        await ctx.send(embed=embed)
    else:
        await ctx.send(f"✅ +{cantidad} XP | Progreso: {char['xp']}/{char['xp_required']}")

@bot.hybrid_command(name="remove_xp", description="Resta experiencia al personaje")
@app_commands.describe(cantidad="Cantidad de XP a restar")
async def remove_xp(ctx, cantidad: int):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    char["xp"] = max(0, char.get("xp", 0) - cantidad)
    save_data()
    await ctx.send(f"✅ -{cantidad} XP | Progreso: {char['xp']}/{char['xp_required']}")

@bot.hybrid_command(name="add_item", description="Añade un item al inventario")
@app_commands.describe(nombre="Nombre del item", cantidad="Cantidad (opcional)", peso="Peso por unidad (opcional)")
async def add_item(ctx, nombre: str, cantidad: int = 1, peso: float = 0.0):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    items = char.setdefault("items", [])
    for item in items:
        if item["name"].lower() == nombre.lower():
            item["qty"] += cantidad
            item["weight_per"] = peso
            save_data()
            return await ctx.send(f"✅ Añadido +{cantidad} **{nombre}**.")
    items.append({"name": nombre, "qty": cantidad, "weight_per": peso})
    save_data()
    await ctx.send(f"✅ **{nombre}** ×{cantidad} añadido al inventario.")

@bot.hybrid_command(name="remove_item", description="Elimina un item del inventario")
@app_commands.describe(nombre="Nombre del item")
async def remove_item(ctx, *, nombre: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    items = char.setdefault("items", [])
    for i, item in enumerate(items):
        if item["name"].lower() == nombre.lower():
            del items[i]
            save_data()
            return await ctx.send(f"✅ Item **{nombre}** eliminado del inventario.")
    await ctx.send(f"❌ No se encontró el item **{nombre}**.")

@bot.hybrid_command(name="set_fame", description="Añade o quita fama")
@app_commands.describe(cantidad="Cantidad de fama (positiva o negativa)")
async def set_fame(ctx, cantidad: int):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    char["fame"] = max(0, char.get("fame", 0) + cantidad)
    save_data()
    await ctx.send(f"⭐ Fama actual: **{char['fame']}**")

# ==================== COMANDOS DE DADOS Y BONIFICADORES ====================

@bot.hybrid_command(name="add_dice_bonus", description="Añade un bonificador personalizado a las tiradas")
@app_commands.describe(nombre="Nombre del bonificador", valor="Valor del bonificador (ej: +5, -3)")
async def add_dice_bonus(ctx, nombre: str, valor: int):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    
    if "dice_extra_bonus" not in char:
        char["dice_extra_bonus"] = {}
    
    char["dice_extra_bonus"][nombre] = valor
    save_data()
    await ctx.send(f"✅ Bonificador añadido: **{nombre}** = {valor:+d}")

@bot.hybrid_command(name="remove_dice_bonus", description="Elimina un bonificador personalizado")
@app_commands.describe(nombre="Nombre del bonificador a eliminar")
async def remove_dice_bonus(ctx, nombre: str):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    
    if nombre in char.get("dice_extra_bonus", {}):
        del char["dice_extra_bonus"][nombre]
        save_data()
        await ctx.send(f"✅ Bonificador **{nombre}** eliminado.")
    else:
        await ctx.send(f"❌ No se encontró el bonificador **{nombre}**.")

@bot.hybrid_command(name="list_dice_bonus", description="Muestra todos los bonificadores de dados")
async def list_dice_bonus(ctx):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    
    bonuses = char.get("dice_extra_bonus", {})
    if not bonuses:
        return await ctx.send("📋 No tienes bonificadores adicionales configurados.")
    
    bonus_list = "\n".join([f"• **{k}**: {v:+d}" for k, v in bonuses.items()])
    embed = discord.Embed(
        title="🎲 Bonificadores de Dados",
        description=bonus_list,
        color=0x00ff88
    )
    embed.set_footer(text=f"Bonificadores totales: {sum(bonuses.values()):+d}")
    await ctx.send(embed=embed)

@bot.hybrid_command(name="roll", description="Tirar dados complejos (ej: 2d20+5d6+3d100+10)")
@app_commands.describe(expresion="Expresión del dado (ej: 2d20+5d6+3d100+10)")
async def roll(ctx, expresion: str):
    resultado = roll_complex_dice(expresion)
    await ctx.send(resultado)

@bot.hybrid_command(name="roll_char", description="Tira el dado del personaje con todos sus bonificadores")
async def roll_char(ctx):
    char = get_active_char(ctx)
    if not char:
        return await ctx.send("❌ No tienes ficha activa.")
    
    dice_expression = char.get("dice_expression", "1d20")
    dice_bonus = char.get("dice_bonus", 0)
    extra_bonus = sum(char.get("dice_extra_bonus", {}).values())
    total_bonus = dice_bonus + extra_bonus
    
    if total_bonus >= 0:
        expresion = f"{dice_expression}+{total_bonus}"
    else:
        expresion = f"{dice_expression}{total_bonus}"
    
    resultado = roll_complex_dice(expresion)
    
    bonus_info = f"\n\n📋 **Bonificadores aplicados:**\n• Expresión base: `{dice_expression}`\n• Bono fijo: {dice_bonus:+d}"
    if extra_bonus != 0:
        bonus_info += f"\n• Bonos adicionales total: {extra_bonus:+d}"
        bonus_details = "\n".join([f"  - {k}: {v:+d}" for k, v in char.get("dice_extra_bonus", {}).items()])
        bonus_info += f"\n{bonus_details}"
    
    await ctx.send(resultado + bonus_info)

# ==================== COMANDO DE FICHA PRINCIPAL ====================

@bot.hybrid_command(name="ficha", description="Muestra tu ficha")
@app_commands.describe(nombre="Nombre de la ficha (opcional)")
async def mostrar_ficha(ctx, nombre: str = None):
    if nombre:
        uid = str(ctx.author.id)
        user_data = get_user_data(uid)
        char = user_data["fichas"].get(nombre)
        if not char:
            return await ctx.send(f"❌ No existe la ficha **{nombre}**.")
    else:
        char = get_active_char(ctx)

    if not char:
        return await ctx.send("❌ No tienes ficha activa o no existe esa ficha. Usa `/crear_ficha`")

    health = char.get("health", {"current": 100, "max": 100})
    current_hp = health.get("current", health.get("max", 100))
    max_hp = health.get("max", 100)
    rct_rank = health.get("rct_rank", "Sin RCT")
    
    hp_percentage = (current_hp / max_hp) * 100 if max_hp > 0 else 0
    hp_bar_length = 20
    filled = int(hp_bar_length * hp_percentage / 100)
    hp_bar = "█" * filled + "░" * (hp_bar_length - filled)

    embed = discord.Embed(title=f"🛡️ {char['name']} 🛡️", description=f"**Propietario:** {ctx.author.mention}", color=0x8B0000)
    embed.add_field(name="Nivel", value=f"**{char['level']}**", inline=True)
    embed.add_field(name="XP", value=f"{char['xp']}/{char['xp_required']}", inline=True)
    embed.add_field(name="Fama", value=f"⭐ {char['fame']}", inline=True)
    
    embed.add_field(name=f"❤️ Salud {current_hp}/{max_hp}", value=f"`{hp_bar}` ({hp_percentage:.1f}%)", inline=False)
    
    rct_emoji = RCT_RANKS.get(rct_rank, {}).get("emoji", "💊") if rct_rank != "Sin RCT" else "💊"
    embed.add_field(name=f"{rct_emoji} RCT", value=rct_rank, inline=True)

    dice_expression = char.get("dice_expression", "1d20")
    dice_bonus = char.get("dice_bonus", 0)
    extra_bonus = sum(char.get("dice_extra_bonus", {}).values())
    total_bonus = dice_bonus + extra_bonus
    
    dice_display = f"**Expresión:** `{dice_expression}`\n**Bonificadores:** {total_bonus:+d}"
    
    if char.get("dice_extra_bonus"):
        bonus_list = "\n".join([f"• {k}: {v:+d}" for k, v in char["dice_extra_bonus"].items()])
        dice_display += f"\n**Bonos adicionales:**\n{bonus_list}"
    
    embed.add_field(name="🎲 Configuración de Dados", value=dice_display, inline=False)
    
    ejemplo_total = dice_bonus + extra_bonus
    if ejemplo_total >= 0:
        ejemplo = f"{dice_expression}+{ejemplo_total}"
    else:
        ejemplo = f"{dice_expression}{ejemplo_total}"
    embed.add_field(name="🎲 Tirada de ejemplo", value=f"`{ejemplo}`", inline=True)

    stats_str = "\n".join([f"{STAT_EMOJIS.get(k, '📊')} **{k}**: {v}" for k, v in char["stats"].items()]) or "Ninguna"
    embed.add_field(name="📊 Estadísticas", value=stats_str, inline=False)

    skills_str = "\n".join([f"• {k}: **{v}**%" for k, v in char["skills"].items()]) or "Ninguna"
    embed.add_field(name="🧠 Habilidades", value=skills_str, inline=False)

    poderes_str = "\n".join([f"• {p}" for p in char.get("poderes", [])]) or "Ninguno"
    embed.add_field(name="🔮 Poderes", value=poderes_str, inline=False)

    pensamientos_str = "\n".join([f"• \"{t}\"" for t in char.get("pensamientos", [])]) or "Ninguno"
    embed.add_field(name="💭 Pensamientos", value=pensamientos_str, inline=False)

    items_str = "\n".join([f"• {item.get('name')} ×{item.get('qty')} (peso: {item.get('qty',1)*item.get('weight_per',0)})"
                           for item in char.get("items", [])]) or "Vacío"
    total_weight = get_total_weight(char)
    embed.add_field(name="🎒 Inventario", value=items_str + f"\n**Peso total:** {total_weight}/50", inline=False)

    quests_str = ", ".join(char.get("quests", [])) or "Ninguna"
    embed.add_field(name="📜 Búsquedas", value=quests_str, inline=False)
    embed.add_field(name="📝 Apariencia", value=char.get("appearance", "Sin descripción"), inline=False)
    embed.add_field(name="🏷️ Clan", value=char.get("clan", "Sin clan"), inline=True)

    if char.get("image_url"):
        embed.set_image(url=char["image_url"])
    elif char.get("clan_image"):
        embed.set_image(url=char["clan_image"])

    pet = char.get("pet", {"name": "Sin mascota", "image_url": None, "skills": []})
    pet_name = pet.get("name", "Sin mascota")
    pet_skills = ", ".join(pet.get("skills", [])) or "Ninguna"

    embed.add_field(
        name=f"🐾 Mascota: {pet_name}",
        value=f"**Habilidades:** {pet_skills}",
        inline=False
    )

    if pet.get("image_url"):
        embed.set_thumbnail(url=pet["image_url"])

    await ctx.send(embed=embed)

    radar_buf = generate_radar_chart(char.get("stats", {}))
    if radar_buf:
        file = discord.File(radar_buf, filename="diagrama.png")
        await ctx.send("📊 **Diagrama de Telaraña:**", file=file)

# ==================== COMANDO LEADERBOARD ====================

@bot.hybrid_command(name="leaderboard", description="Muestra el top 10")
@app_commands.describe(tipo="Tipo: nivel o fama")
async def leaderboard(ctx, tipo: str = "nivel"):
    tipo = tipo.lower()
    if tipo not in ["nivel", "fama"]:
        return await ctx.send("❌ Usa: `nivel` o `fama`")

    all_chars = []
    for uid, user_data in characters.items():
        for char_name, char in user_data.get("fichas", {}).items():
            score = char.get("level", 1) if tipo == "nivel" else char.get("fame", 0)
            member = ctx.guild.get_member(int(uid)) if ctx.guild else None
            all_chars.append({
                "nombre": char["name"],
                "dueño": member.mention if member else "Desconocido",
                "score": score,
                "nivel": char.get("level", 1),
                "fama": char.get("fame", 0)
            })

    all_chars.sort(key=lambda x: x["score"], reverse=True)
    top10 = all_chars[:10]

    if not top10:
        return await ctx.send("❌ Aún no hay fichas creadas.")

    embed = discord.Embed(title=f"🏆 Leaderboard - {tipo.upper()}", color=0xFFD700)
    for i, entry in enumerate(top10, 1):
        emoji = "👑" if i == 1 else "🥈" if i == 2 else "🥉" if i == 3 else f"{i}."
        embed.add_field(
            name=f"{emoji} {entry['nombre']}",
            value=f"Dueño: {entry['dueño']}\nNivel: {entry['nivel']} | Fama: {entry['fama']}",
            inline=False
        )
    await ctx.send(embed=embed)

# ==================== COMANDO HELP ====================

@bot.hybrid_command(name="help", description="Muestra todos los comandos disponibles")
async def help_command(ctx):
    embed = discord.Embed(
        title="🛡️ **Menú de Ayuda - Fichas RPG**",
        description="Lista completa de todos los comandos del bot:",
        color=0x8B0000
    )

    categorias = {
        "📋 Gestión de Fichas": [],
        "📊 Estadísticas y Habilidades": [],
        "🎲 Dados y Bonificadores": [],
        "🎲 Progreso e Inventario": [],
        "🐾 Mascota": [],
        "❤️ Salud y Curación": [],
        "🏆 Otros Comandos": []
    }

    for command in bot.commands:
        if command.name == "help":
            continue
        desc = command.description or "Sin descripción"
        
        if command.name in ["crear_ficha", "ficha", "set_clan", "set_imagen", "set_nombre_ficha", "mis_fichas", "cambiar_ficha", "set_apariencia"]:
            categorias["📋 Gestión de Fichas"].append(f"`/{command.name}` - {desc}")
        elif command.name in ["set_stat", "remove_stat", "set_skill", "remove_skill", "add_poder", "remove_poder", 
                              "add_pensamiento", "remove_pensamiento", "clear_pensamientos", "list_stats", "list_skills"]:
            categorias["📊 Estadísticas y Habilidades"].append(f"`/{command.name}` - {desc}")
        elif command.name in ["set_dado_complejo", "ver_dado", "add_dice_bonus", "remove_dice_bonus", "list_dice_bonus", "roll", "roll_char"]:
            categorias["🎲 Dados y Bonificadores"].append(f"`/{command.name}` - {desc}")
        elif command.name in ["add_xp", "remove_xp", "add_item", "remove_item", "set_fame"]:
            categorias["🎲 Progreso e Inventario"].append(f"`/{command.name}` - {desc}")
        elif command.name in ["set_mascota", "set_nombre_mascota", "set_imagen_mascota"]:
            categorias["🐾 Mascota"].append(f"`/{command.name}` - {desc}")
        elif command.name in ["rct", "curar", "damage", "set_max_hp", "ver_hp", "curar_a", "dañar_a"]:
            categorias["❤️ Salud y Curación"].append(f"`/{command.name}` - {desc}")
        else:
            categorias["🏆 Otros Comandos"].append(f"`/{command.name}` - {desc}")

    for titulo, cmds in categorias.items():
        if cmds:
            embed.add_field(name=titulo, value="\n".join(cmds), inline=False)

    embed.set_footer(text=f"Total de comandos: {len([c for c in bot.commands if c.name != 'help'])}")
    await ctx.send(embed=embed)

# ==================== INICIO DEL BOT CON TOKEN SEGURO ====================
if __name__ == "__main__":
    print("🚀 Iniciando bot...")
    print(f"🔍 Token configurado: {'✅ Sí' if TOKEN else '❌ No'}")
    try:
        bot.run(TOKEN)
    except discord.LoginFailure:
        print("❌ ERROR: Token inválido. Verifica que el token sea correcto.")
    except Exception as e:
        print(f"❌ ERROR inesperado: {e}")