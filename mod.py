import re
from pathlib import Path

BASE = Path('core/src/main/java/com/shatteredpixel/shatteredpixeldungeon')
ROOT = 'com.shatteredpixel.shatteredpixeldungeon'
HEAD = 'package ' + ROOT + ';\n\n'

def imports(names):
    return ''.join('import ' + (n if n.startswith(('com.watabou', 'java.')) else ROOT + '.' + n) + ';\n'
                   for n in names.split()) + '\n'

WATCH = r'''public class TimeWatch {

	public static final int UNSET = 0, ETERNAL = 1, CHALLENGE = 2;
	public static int mode = UNSET;
	public static int charges = 3;
	private static int uses = 0;
	private static int wound = 1;
	private static int[] rooms = new int[31];
	private static int[] echoes = new int[31];

	private static final ArrayList<Snapshot> history = new ArrayList<>();
	private static Snapshot pending;
	private static int arrived;
	private static int slot = -1;
	private static long seed;
	private static boolean asked;

	private static class Snapshot {
		int turn, depth, branch;
		Bundle game, level;
	}

	public static synchronized void reset() {
		mode = UNSET;
		charges = 3;
		uses = 0;
		wound = 1;
		rooms = new int[31];
		echoes = new int[31];
		history.clear();
		pending = null;
		arrived = 0;
		asked = false;
	}

	public static void store(Bundle b) {
		b.put("watch_mode", mode);
		b.put("watch_charges", charges);
		b.put("watch_uses", uses);
		b.put("watch_wound", wound);
		b.put("watch_rooms", rooms);
		b.put("watch_echoes", echoes);
	}

	public static void load(Bundle b) {
		if (!b.contains("watch_mode")) {
			reset();
			return;
		}
		mode = b.getInt("watch_mode");
		charges = b.getInt("watch_charges");
		uses = b.getInt("watch_uses");
		wound = b.getInt("watch_wound");
		rooms = b.getIntArray("watch_rooms");
		echoes = b.getIntArray("watch_echoes");
	}

	private static int turn() {
		TimeTicker t = Dungeon.hero.buff(TimeTicker.class);
		return t == null ? 0 : t.turns;
	}

	// called each time the hero waits for input
	public static synchronized void record() {
		Hero hero = Dungeon.hero;
		if (pending != null || hero == null || !hero.isAlive()) return;
		if (slot != GamesInProgress.curSlot || seed != Dungeon.seed) {
			history.clear();
			slot = GamesInProgress.curSlot;
			seed = Dungeon.seed;
		}
		Buff.affect(hero, TimeTicker.class);
		if (arrived > 0) welcomeBack(hero);
		if (mode == CHALLENGE && Dungeon.depth % 5 == 1 && Dungeon.depth > wound) {
			wound = Dungeon.depth;
			if (charges < 3) charges++;
			GLog.p("The watch winds itself once.");
		}
		if (mode == UNSET && Dungeon.depth == 1 && !asked) {
			asked = true;
			chooseMode();
		}
		int turn = turn();
		if (!history.isEmpty()) {
			Snapshot last = history.get(history.size() - 1);
			if (turn < last.turn) history.clear();
			else if (turn == last.turn && Dungeon.depth == last.depth) return;
		}
		try {
			Dungeon.saveAll();
			Snapshot s = new Snapshot();
			s.turn = turn;
			s.depth = Dungeon.depth;
			s.branch = Dungeon.branch;
			s.game = FileUtils.bundleFromFile(GamesInProgress.gameFile(slot));
			s.level = FileUtils.bundleFromFile(GamesInProgress.depthFile(slot, s.depth, s.branch));
			history.add(s);
			if (history.size() > 40) history.remove(0);
		} catch (Exception e) {
			ShatteredPixelDungeon.reportException(e);
		}
	}

	private static synchronized boolean travel(int turns, boolean death) {
		if (pending != null || history.isEmpty()) return false;
		int target = turn() - turns;
		int i = history.size() - 1;
		while (i > 0 && history.get(i).turn > target) i--;
		pending = history.get(i);
		while (history.size() > i + 1) history.remove(history.size() - 1);
		arrived = death ? 2 : 1;
		uses++;
		if (mode != ETERNAL) charges--;
		Game.runOnRenderThread(new Callback() {
			@Override
			public void call() {
				InterlevelScene.mode = InterlevelScene.Mode.CONTINUE;
				Game.switchScene(InterlevelScene.class);
			}
		});
		return true;
	}

	// runs after the old game screen has stopped, so nothing can overwrite the past
	public static synchronized void applyPending() {
		Snapshot s = pending;
		if (s == null) return;
		pending = null;
		try {
			store(s.game);
			FileUtils.bundleToFile(GamesInProgress.depthFile(slot, s.depth, s.branch), s.level);
			FileUtils.bundleToFile(GamesInProgress.gameFile(slot), s.game);
			GamesInProgress.setUnknown(slot);
		} catch (Exception e) {
			ShatteredPixelDungeon.reportException(e);
		}
	}

	public static boolean saveFromDeath(Hero hero) {
		if (pending == null) {
			if (slot != GamesInProgress.curSlot || seed != Dungeon.seed) return false;
			if (hero.belongings.getItem(ChronoWatch.class) == null) return false;
			if (mode != ETERNAL && charges <= 0) return false;
			if (!travel(20, true)) return false;
		}
		hero.HP = 1;
		return true;
	}

	private static void welcomeBack(Hero hero) {
		boolean death = arrived == 2;
		arrived = 0;
		GameScene.flash(0x8066CCFF);
		Sample.INSTANCE.play(Assets.Sounds.TELEPORT);
		Buff.prolong(hero, MindVision.class, 3f);
		Dungeon.observe();
		GLog.p(death ? "You remember dying. The watch remembers it too." : "Tick... you remember what comes next.");
		if (uses % 7 == 0) {
			Dungeon.level.drop(new TitanShard(), hero.pos).sprite.drop();
			GLog.p("The seventh loop: your other self left a gift at your feet.");
		}
	}

	public static void chooseMode() {
		Game.runOnRenderThread(new Callback() {
			@Override
			public void call() {
				GameScene.show(new WndOptions("Watch of the Seventh Loop",
						"A strange watch waits near you. How should it serve you in this world? This cannot be changed.",
						"Eternal: no limits", "Challenge: 3 charges") {
					@Override
					protected void onSelect(int index) {
						mode = index == 0 ? ETERNAL : CHALLENGE;
					}
					@Override
					public void onBackPressed() {
						// a choice must be made
					}
				});
			}
		});
	}

	public static void openRewind() {
		if (mode == UNSET) {
			chooseMode();
		} else if (mode == CHALLENGE && charges <= 0) {
			GLog.w("The hands are frozen. Pass a boss to wind it again.");
		} else if (history.size() < 2) {
			GLog.w("The watch has nothing to remember yet.");
		} else {
__WINDOW__
		}
	}

	private static void rewind(int turns) {
		if (turns < 1) return;
		if (mode == CHALLENGE) turns = Math.min(turns, 20);
		travel(turns, false);
	}

	private static int distance(int a, int b, int w) {
		return Math.max(Math.abs(a % w - b % w), Math.abs(a / w - b / w));
	}

	private static boolean free(Level level, int c) {
		int t = level.map[c];
		if (t != Terrain.EMPTY && t != Terrain.EMPTY_DECO && t != Terrain.GRASS && t != Terrain.EMPTY_SP) return false;
		if (level.heaps.get(c) != null) return false;
		for (Mob m : level.mobs) if (m.pos == c) return false;
		return true;
	}

	// floor 1: the watch, and a dead traveller's bones with his note
	public static void furnish(Level level) {
		if (Dungeon.depth != 1 || Dungeon.branch != 0) return;
		int w = level.width();
		int entrance = level.entrance();
		int watch = entrance, bones = entrance, best = Integer.MAX_VALUE;
		for (int c = w + 1; c < level.length() - w - 1; c++) {
			int d = distance(c, entrance, w);
			if (d < 2 || d >= best || !free(level, c)) continue;
			for (int n : new int[]{c - 1, c + 1, c - w, c + w}) {
				if (n != entrance && free(level, n)) {
					watch = c;
					bones = n;
					best = d;
					break;
				}
			}
		}
		level.drop(new ChronoWatch(), watch);
		level.drop(new StrangeNote(), bones).type = Heap.Type.SKELETON;
		level.drop(new Gold(15), bones);
	}

	public static void echoRoom(Hero hero) {
		if (mode == UNSET) {
			chooseMode();
			return;
		}
		Level level = Dungeon.level;
		int depth = Dungeon.depth;
		int w = level.width();
		if (Dungeon.branch != 0 || Dungeon.bossLevel() || depth >= rooms.length) {
			GLog.w("No echo can form here.");
			return;
		}
		int center = rooms[depth];
		if (center <= 0 || center >= level.length()
				|| level.map[center] == Terrain.WALL || level.map[center] == Terrain.WALL_DECO) {
			center = carve(level, hero.pos);
			if (center == -1) {
				GLog.w("No wall on this floor is thick enough for an echo.");
				return;
			}
			rooms[depth] = center;
			int dx = center % w - hero.pos % w, dy = center / w - hero.pos / w;
			GLog.p("An echo room opens to the " + (dy < 0 ? "north" : dy > 0 ? "south" : "")
					+ (dx < 0 ? "west" : dx > 0 ? "east" : "") + ". Check your map.");
		} else {
			GLog.p("The echo room fills again.");
		}
		echoes[depth]++;
		fill(level, center);
		if (mode == CHALLENGE && echoes[depth] > 1) summon(level, center, Math.min(3, echoes[depth] - 1));
		Sample.INSTANCE.play(Assets.Sounds.EVOKE);
		hero.spendAndNext(1f);
	}

	private static void fill(Level level, int center) {
		int w = level.width();
		int[] spots = {-w - 1, -w, -w + 1, -1, 1, w - 1};
		Item[] loot = {new PotionOfHealing(), new ScrollOfUpgrade(), new TitanShard(),
				new Gold(30 + 10 * Dungeon.depth), Generator.random(), Generator.random()};
		for (int i = 0; i < loot.length; i++) {
			level.drop(loot[i], center + spots[i]).sprite.drop();
		}
	}

	private static void summon(Level level, int center, int count) {
		int w = level.width();
		int[] spots = {w + 1, w, 0};
		for (int i = 0; i < count; i++) {
			if (Actor.findChar(center + spots[i]) != null) continue;
			Mob mob = level.createMob();
			if (mob == null) return;
			mob.pos = center + spots[i];
			mob.state = mob.HUNTING;
			GameScene.add(mob);
		}
		GLog.w("Guardians answer the echo!");
	}

	// is there a solid block behind this cell, in direction (dx, dy)?
	private static boolean fits(Level level, int x, int y, int dx, int dy) {
		int w = level.width(), h = level.length() / w;
		for (int k = 1; k <= 5; k++) {
			for (int j = -2; j <= 2; j++) {
				int cx = x + dx * k + (dy != 0 ? j : 0);
				int cy = y + dy * k + (dx != 0 ? j : 0);
				if (cx < 0 || cy < 0 || cx >= w || cy >= h) return false;
				int t = level.map[cx + cy * w];
				if (t != Terrain.WALL && t != Terrain.WALL_DECO) return false;
			}
		}
		return true;
	}

	// carves a 3x3 room with a door next to the nearest explored floor that has room for it
	private static int carve(Level level, int from) {
		int w = level.width();
		int door = -1, step = 0, side = 0, best = Integer.MAX_VALUE;
		int[][] dirs = {{0, -1}, {0, 1}, {-1, 0}, {1, 0}};
		for (int f = 0; f < level.length(); f++) {
			if (!level.visited[f] || !level.passable[f] || distance(f, from, w) >= best) continue;
			for (int[] d : dirs) {
				if (fits(level, f % w, f / w, d[0], d[1])) {
					best = distance(f, from, w);
					step = d[0] + d[1] * w;
					side = d[0] == 0 ? 1 : w;
					door = f + step;
					break;
				}
			}
		}
		if (door == -1) return -1;
		for (int k = 1; k <= 3; k++) {
			for (int j = -1; j <= 1; j++) Level.set(door + step * k + side * j, Terrain.EMPTY_SP);
		}
		Level.set(door, Terrain.DOOR);
		for (int k = 0; k <= 4; k++) {
			for (int j = -2; j <= 2; j++) {
				int c = door + step * k + side * j;
				level.discoverable[c] = true;
				level.visited[c] = true;
			}
		}
		GameScene.updateMap();
		Dungeon.observe();
		return door + step * 2;
	}
}
'''

ITEM = r'''public class ChronoWatch extends Item {

	private static final String AC_REWIND = "REWIND";
	private static final String AC_ECHO = "ECHO";

	{
		image = new TimekeepersHourglass().image;
		unique = true;
__DEFAULT__(AC_REWIND)
	}

	@Override
	public ArrayList<String> actions(Hero hero) {
		ArrayList<String> actions = super.actions(hero);
		actions.add(AC_REWIND);
		actions.add(AC_ECHO);
		return actions;
	}

	public String actionName(String action, Hero hero) {
		if (action.equals(AC_REWIND)) return "REWIND";
		if (action.equals(AC_ECHO)) return "ECHO ROOM";
		return Messages.get(this, "ac_" + action);
	}

	@Override
	public void execute(Hero hero, String action) {
		super.execute(hero, action);
		if (action.equals(AC_REWIND)) TimeWatch.openRewind();
		else if (action.equals(AC_ECHO)) TimeWatch.echoRoom(hero);
	}

	@Override
	public boolean isUpgradable() { return false; }

	@Override
	public boolean isIdentified() { return true; }

	@Override
	public String name() { return "watch of the seventh loop"; }

	@Override
	public String desc() {
		String text = "A cracked pocket watch. Its hands walk backwards when you look away.\n\n";
		if (TimeWatch.mode == TimeWatch.ETERNAL) text += "Eternal: use it as often as you like.";
		if (TimeWatch.mode == TimeWatch.CHALLENGE) text += "Challenge: " + TimeWatch.charges
				+ " of 3 charges, 20 turns at most. Passing a boss winds it once.";
		return text + "\n\nIf you die carrying it, it pulls you 20 turns back.";
	}
}
'''

NOTE = r'''public class StrangeNote extends Item {

	private static final String AC_READ = "READ";

	{
		image = new Guidebook().image;
		unique = true;
__DEFAULT__(AC_READ)
	}

	@Override
	public ArrayList<String> actions(Hero hero) {
		ArrayList<String> actions = super.actions(hero);
		actions.add(AC_READ);
		return actions;
	}

	public String actionName(String action, Hero hero) {
		if (action.equals(AC_READ)) return "READ";
		return Messages.get(this, "ac_" + action);
	}

	@Override
	public void execute(Hero hero, String action) {
		super.execute(hero, action);
		if (action.equals(AC_READ)) {
			GameScene.show(new WndMessage("This is the seventh time I write this note.\n\n"
					+ "The watch remembers. You will not.\n\n"
					+ "The bones beside it are mine. Or they will be yours. I no longer know.\n\n"
					+ "Do not trust the last hand."));
		}
	}

	@Override
	public boolean isUpgradable() { return false; }

	@Override
	public boolean isIdentified() { return true; }

	@Override
	public String name() { return "strange note"; }

	@Override
	public String desc() { return "A yellowed page. The handwriting looks a little like yours."; }
}
'''

SHARD = r'''public class TitanShard extends Item {

	private static final String AC_FORGE = "FORGE";

	{
		image = new DarkGold().image;
		stackable = true;
__DEFAULT__(AC_FORGE)
	}

	@Override
	public ArrayList<String> actions(Hero hero) {
		ArrayList<String> actions = super.actions(hero);
		actions.add(AC_FORGE);
		return actions;
	}

	public String actionName(String action, Hero hero) {
		if (action.equals(AC_FORGE)) return "FORGE";
		return Messages.get(this, "ac_" + action);
	}

	@Override
	public void execute(final Hero hero, String action) {
		super.execute(hero, action);
		if (!action.equals(AC_FORGE)) return;
		GameScene.show(new WndOptions("Titan Shard", "What should grow by 5 levels?", "Weapon", "Armor") {
			@Override
			protected void onSelect(int index) {
				Item target;
				if (index == 0) target = hero.belongings.weapon();
				else target = hero.belongings.armor();
				if (target == null) {
					GLog.w("Equip it first.");
					return;
				}
				for (int i = 0; i < 5; i++) target.upgrade();
				TitanShard.this.detach(hero.belongings.backpack);
				GameScene.flash(0x80FFAA00);
				Sample.INSTANCE.play(Assets.Sounds.EVOKE);
				GLog.p(target.level() >= 15 ? "TITAN! It has grown gigantic." : "It grows.");
				hero.spendAndNext(1f);
			}
		});
	}

	@Override
	public boolean isUpgradable() { return false; }

	@Override
	public boolean isIdentified() { return true; }

	@Override
	public String name() { return "titan shard"; }

	@Override
	public String desc() { return "A heavy splinter from a giant's anvil. It adds 5 levels to your weapon or armor, with no limit."; }
}
'''

TICKER = r'''public class TimeTicker extends Buff {

	public int turns = 0;

	@Override
	public boolean act() {
		turns++;
		spend(TICK);
		return true;
	}

	@Override
	public void storeInBundle(Bundle bundle) {
		super.storeInBundle(bundle);
		bundle.put("turns", turns);
	}

	@Override
	public void restoreFromBundle(Bundle bundle) {
		super.restoreFromBundle(bundle);
		turns = bundle.getInt("turns");
	}
}
'''

# typing window if the game has the expected text box, otherwise preset buttons
TYPED = '''			GameScene.show(new com.shatteredpixel.shatteredpixeldungeon.windows.WndTextInput("Rewind",
					"How many turns back?" + (mode == CHALLENGE ? " (max 20, charges: " + charges + ")" : ""),
					"20", 3, false, "Rewind", "Cancel") {
				@Override
				public void onSelect(boolean positive, String text) {
					if (!positive) return;
					try {
						rewind(Integer.parseInt(text.trim()));
					} catch (NumberFormatException e) {
						GLog.w("Type a number.");
					}
				}
			});'''

PRESETS = '''			GameScene.show(new WndOptions("Rewind", "How many turns back?", "5", "10", "20", "50") {
				@Override
				protected void onSelect(int index) {
					int[] turns = {5, 10, 20, 50};
					rewind(turns[index]);
				}
			});'''

def read(name):
    p = BASE / name
    return p.read_text(encoding='utf-8') if p.exists() else ''

box = re.search(r'public\s+WndTextInput\s*\(([^)]*)\)', read('windows/WndTextInput.java'))
types = [p.split()[-2] for p in box.group(1).split(',')] if box else []
typed = types == ['String', 'String', 'String', 'int', 'boolean', 'String', 'String']
has_default = re.search(r'String\s+defaultAction\s*[;=]', read('items/Item.java')) is not None

def default(code):
    line = (lambda m: '\t\tdefaultAction = ' + m.group(1) + ';') if has_default else (lambda m: '')
    return re.sub(r'__DEFAULT__\((\w+)\)', line, code)

COMMON = 'actors.hero.Hero items.Item messages.Messages scenes.GameScene java.util.ArrayList '
FILES = {
    'TimeWatch': imports('actors.Actor actors.buffs.Buff actors.buffs.MindVision actors.hero.Hero actors.mobs.Mob '
                         'items.Generator items.Gold items.Heap items.Item items.potions.PotionOfHealing '
                         'items.scrolls.ScrollOfUpgrade levels.Level levels.Terrain scenes.GameScene '
                         'scenes.InterlevelScene utils.GLog windows.WndOptions com.watabou.noosa.Game '
                         'com.watabou.noosa.audio.Sample com.watabou.utils.Bundle com.watabou.utils.Callback '
                         'com.watabou.utils.FileUtils java.util.ArrayList')
                 + WATCH.replace('__WINDOW__', TYPED if typed else PRESETS),
    'ChronoWatch': imports(COMMON + 'items.artifacts.TimekeepersHourglass') + default(ITEM),
    'StrangeNote': imports(COMMON + 'items.journal.Guidebook windows.WndMessage') + default(NOTE),
    'TitanShard': imports(COMMON + 'items.quest.DarkGold utils.GLog windows.WndOptions '
                          'com.watabou.noosa.audio.Sample') + default(SHARD),
    'TimeTicker': imports('actors.buffs.Buff com.watabou.utils.Bundle') + TICKER,
}

W = ROOT + '.TimeWatch.'
PATCHES = {
    'actors/hero/Hero.java': [
        ('GameScene.ready();', '{}\n\t\t' + W + 'record();'),
        ('Ankh ankh = null;', 'if (' + W + 'saveFromDeath(this)) return;\n\n\t\t{}'),
    ],
    'Dungeon.java': [
        ('bundle.put( BRANCH, branch );', '{}\n\t\t\tTimeWatch.store( bundle );'),
        ('branch = bundle.getInt( BRANCH );', '{}\n\t\tTimeWatch.load( bundle );'),
        ('LimitedDrops.reset();', '{}\n\t\tTimeWatch.reset();'),
        ('level.create();', '{}\n\t\tTimeWatch.furnish( level );'),
    ],
    'scenes/GameScene.java': [
        ('Emitter.freezeEmitters = false;', '{}\n\t\t' + W + 'applyPending();'),
    ],
}

for name, patches in PATCHES.items():
    text = read(name)
    for anchor, template in patches:
        if text.count(anchor) != 1:
            raise SystemExit('anchor not found once in ' + name + ': ' + anchor)
        text = text.replace(anchor, template.replace('{}', anchor))
    (BASE / name).write_text(text, encoding='utf-8')

for name, code in FILES.items():
    (BASE / (name + '.java')).write_text(HEAD + code, encoding='utf-8')

print('mod applied; typing window:', typed, '; default action:', has_default)
