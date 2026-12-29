import re
from pathlib import Path

BASE = Path('core/src/main/java/com/shatteredpixel/shatteredpixeldungeon')
ROOT = 'com.shatteredpixel.shatteredpixeldungeon'
HEAD = 'package ' + ROOT + ';\n\n'

def imports(names):
    return ''.join('import ' + (n if n.startswith(('com.watabou', 'java.')) else ROOT + '.' + n) + ';\n'
                   for n in names.split()) + '\n'

WATCH = r'''public class TimeWatch {

	public static final int UNSET = 0, ETERNAL = 1, CHALLENGE = 2, STORY = 3;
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
		if (mode != ETERNAL && Dungeon.depth % 5 == 1 && Dungeon.depth > wound) {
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
		if (mode == STORY && uses % 3 == 0) hunters(hero);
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
						"Story: the watchmaker's tale", "Eternal: no story", "Challenge: no story") {
					@Override
					protected void onSelect(int index) {
						mode = index == 0 ? STORY : index == 1 ? ETERNAL : CHALLENGE;
						if (mode == STORY) GameScene.show(new WndMessage(Story.intro(Dungeon.hero)));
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
		} else if (mode != ETERNAL && charges <= 0) {
			GLog.w("The hands are frozen. Pass a boss to wind it again.");
		} else if (history.size() < 2) {
			GLog.w("The watch has nothing to remember yet.");
		} else {
__WINDOW__
		}
	}

	private static void rewind(int turns) {
		if (turns < 1) return;
		if (mode != ETERNAL) turns = Math.min(turns, 20);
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
		if (Dungeon.branch != 0) return;
		if (mode == STORY) populate(level);
		if (Dungeon.depth != 1) return;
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
		} else if (mode == STORY) {
			GLog.w("The echo is spent on this floor.");
			return;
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
			if (mode == STORY && (i == 1 || i == 5)) continue;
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

	private static void hunters(Hero hero) {
		Level level = Dungeon.level;
		int w = level.width(), found = 0;
		for (int c = 0; c < level.length() && found < 2; c++) {
			if (!level.passable[c] || distance(c, hero.pos, w) != 3 || Actor.findChar(c) != null) continue;
			Mob mob = level.createMob();
			if (mob == null) return;
			mob.pos = c;
			mob.state = mob.HUNTING;
			GameScene.add(mob);
			mob.beckon(hero.pos);
			found++;
		}
		if (found > 0) GLog.w("The King felt that. His hunters are coming!");
	}

	// story mode: Bram's pages at the start of each region, adventurers along the way
	private static void populate(Level level) {
		int d = Dungeon.depth;
		if (d == 6 || d == 11 || d == 16) {
			int cell = openCell(level, 2);
			if (cell != -1) {
				BramPage page = new BramPage();
				page.page = d / 5;
				level.drop(page, cell);
			}
		}
		if (d == 2 || d == 4 || d == 7 || d == 9 || d == 12 || d == 14 || d == 17 || d == 19) {
			int cell = openCell(level, 3);
			if (cell != -1) {
				Adventurer friend = new Adventurer();
				friend.kind = (d / 2) % 4;
				friend.pos = cell;
				level.mobs.add(friend);
			}
		}
	}

	// nearest open spot to the entrance, so nobody stands in a doorway or corridor
	private static int openCell(Level level, int min) {
		int w = level.width(), best = -1, bestDist = Integer.MAX_VALUE;
		int[] around = {-w - 1, -w, -w + 1, -1, 1, w - 1, w, w + 1};
		for (int c = w + 1; c < level.length() - w - 1; c++) {
			int dist = distance(c, level.entrance(), w);
			if (dist < min || dist >= bestDist || !free(level, c)) continue;
			boolean open = true;
			for (int n : around) if (!level.passable[c + n]) open = false;
			if (open) {
				best = c;
				bestDist = dist;
			}
		}
		return best;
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
		if (TimeWatch.mode == TimeWatch.STORY) text += "Story: " + TimeWatch.charges
				+ " of 3 charges, 20 turns at most. The King can feel it tick.";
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
			GameScene.show(new WndMessage(TimeWatch.mode == TimeWatch.STORY ? Story.PAGES[0] : "This is the seventh time I write this note.\n\n"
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
		GameScene.show(new WndOptions("Titan Shard", "What should grow?", "Weapon", "Armor") {
			@Override
			protected void onSelect(int index) {
				Item target;
				if (index == 0) target = hero.belongings.weapon();
				else target = hero.belongings.armor();
				if (target == null) {
					GLog.w("Equip it first.");
					return;
				}
				int levels = TimeWatch.mode == TimeWatch.STORY ? 1 : 5;
				for (int i = 0; i < levels; i++) target.upgrade();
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
	public String desc() { return "A heavy splinter from a giant's anvil. It makes your weapon or armor grow, with no limit."; }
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
					"How many turns back?" + (mode != ETERNAL ? " (max 20, charges: " + charges + ")" : ""),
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
                         'scenes.InterlevelScene utils.GLog windows.WndOptions windows.WndMessage com.watabou.noosa.Game '
                         'com.watabou.noosa.audio.Sample com.watabou.utils.Bundle com.watabou.utils.Callback '
                         'com.watabou.utils.FileUtils java.util.ArrayList')
                 + WATCH.replace('__WINDOW__', TYPED if typed else PRESETS),
    'ChronoWatch': imports(COMMON + 'items.artifacts.TimekeepersHourglass') + default(ITEM),
    'StrangeNote': imports(COMMON + 'items.journal.Guidebook windows.WndMessage') + default(NOTE),
    'TitanShard': imports(COMMON + 'items.quest.DarkGold utils.GLog windows.WndOptions '
                          'com.watabou.noosa.audio.Sample') + default(SHARD),
    'TimeTicker': imports('actors.buffs.Buff com.watabou.utils.Bundle') + TICKER,
}


STORY_SRC = r'''public class Story {

	public static final String[] PAGES = {
		"To whoever finds this: I did not make it. Seven times I turned the hands back to reach the sun. "
				+ "The watch is spent for me. Do not let the King have it.\n\n- Bram, watchmaker of the dwarf city",
		"A prisoner opened the gate for me, a young woman, tired and ill. She asked one thing: that the King's men "
				+ "never find her child. Outside, an old wandmaker gave me bread. He already knew what the watch was.",
		"They sent the great machine after me. The wandmaker once sat on the Mages' Council. The Council wanted "
				+ "the watch as badly as my King did. He walked out rather than help them take it.",
		"Today I saw the King use my watch. A man died. The King turned the hands and killed him again, "
				+ "to learn which death hurts most. Tonight I take it back."
	};

	public static String intro(Hero hero) {
		String text = "You know nothing of your mother. Somewhere below, something is ticking.";
		if (hero.heroClass == HeroClass.MAGE) text += "\n\nThe old wandmaker who taught you never said "
				+ "why he left the Mages' Council.";
		return text;
	}
}
'''

PAGE_SRC = r'''public class BramPage extends Item {

	private static final String AC_READ = "READ";
	public int page = 1;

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
		if (action.equals(AC_READ)) GameScene.show(new WndMessage(Story.PAGES[page]));
	}

	@Override
	public boolean isUpgradable() { return false; }

	@Override
	public boolean isIdentified() { return true; }

	@Override
	public String name() { return "Bram's page"; }

	@Override
	public String desc() { return "A page torn from a watchmaker's journal."; }

	@Override
	public void storeInBundle(Bundle bundle) {
		super.storeInBundle(bundle);
		bundle.put("page", page);
	}

	@Override
	public void restoreFromBundle(Bundle bundle) {
		super.restoreFromBundle(bundle);
		page = bundle.getInt("page");
	}
}
'''

NPC_SRC = r'''public class Adventurer extends NPC {

	private static final String[] NAMES = {"Sella the huntress", "Dorran the warrior", "Nim the rogue", "Ilse the duelist"};
	private static final String[] WHO = {
		"I came down for dwarven gold. Now I only want to see the sky again.",
		"I was a city guard. My captain went below and never came back, so here I am.",
		"I open things that are locked. Some of them should have stayed locked.",
		"I am looking for someone who can beat me. So far only the stairs have come close."
	};
	private static final String[] NEWS = {
		"They say a dwarf lies dead near the sewer entrance, and that he died seven times.",
		"A prisoner once opened a gate for a dwarf. The guards never forgave her.",
		"That machine in the caves was not built to mine. It was sent to hunt someone.",
		"Every clock in the dwarf city stopped on the same night.",
		"The King wanted time itself, to bargain with what lives down here."
	};

	public int kind = 0;
	private boolean gifted = false;

	{
		spriteClass = AdventurerSprite.class;
		properties.add(Property.IMMOVABLE);
	}

	public CharSprite sprite() { return new AdventurerSprite(kind); }

	@Override
	public String name() { return NAMES[kind]; }

	public String description() { return "An adventurer like you, resting for a moment."; }

	@Override
	public int defenseSkill(Char enemy) { return 1000000; }

	@Override
	public void damage(int dmg, Object src) { }

	@Override
	public boolean reset() { return true; }

	@Override
	public boolean interact(Char c) {
		sprite.turnTo(pos, c.pos);
		if (c == Dungeon.hero) {
			Game.runOnRenderThread(new Callback() {
				@Override
				public void call() { talk(); }
			});
		}
		return true;
	}

	// they admire strong gear, and fear monstrous gear
	private void talk() {
		Hero hero = Dungeon.hero;
		int power = 0;
		if (hero.belongings.weapon() != null) power += hero.belongings.weapon().level();
		if (hero.belongings.armor() != null) power += hero.belongings.armor().level();

		if (power >= 15) {
			Dungeon.level.drop(new Gold(50 + 20 * Dungeon.depth), pos).sprite.drop();
			Dungeon.level.drop(new PotionOfHealing(), pos).sprite.drop();
			GameScene.show(new WndMessage(NAMES[kind] + ": By the gods... no one should carry power like that. "
					+ "Take it all, just let me go!"));
			destroy();
			sprite.die();
			return;
		}

		String hello = "Another soul down here! Sit a moment.";
		if (power >= 6) {
			hello = "Look at that gear! I have never seen anything like it.";
			if (!gifted) {
				gifted = true;
				Dungeon.level.drop(new PotionOfHealing(), hero.pos).sprite.drop();
				hello += " Here, you will put this to better use.";
			}
		}
		final boolean mage = hero.heroClass == HeroClass.MAGE;
		String[] options = mage
				? new String[]{"Who are you?", "Any news?", "The Mages' Council?", "Farewell"}
				: new String[]{"Who are you?", "Any news?", "Farewell"};
		GameScene.show(new WndOptions(NAMES[kind], hello, options) {
			@Override
			protected void onSelect(int index) {
				if (index == 0) GameScene.show(new WndMessage(WHO[kind]));
				else if (index == 1) GameScene.show(new WndMessage(NEWS[Math.min(4, (Dungeon.depth - 1) / 5)]));
				else if (index == 2 && mage) GameScene.show(new WndMessage("An old wandmaker walked out on them, "
						+ "and they never forgave him. If you are his student, watch your back."));
			}
		});
	}

	@Override
	public void storeInBundle(Bundle bundle) {
		super.storeInBundle(bundle);
		bundle.put("kind", kind);
		bundle.put("gifted", gifted);
	}

	@Override
	public void restoreFromBundle(Bundle bundle) {
		super.restoreFromBundle(bundle);
		kind = bundle.getInt("kind");
		gifted = bundle.getBoolean("gifted");
	}
}
'''

SPRITE_SRC = r'''public class AdventurerSprite extends MobSprite {

	public AdventurerSprite() { this(0); }

	public AdventurerSprite(int kind) {
		super();
		String[] sheets = {Assets.Sprites.HUNTRESS, Assets.Sprites.WARRIOR, Assets.Sprites.ROGUE, Assets.Sprites.DUELIST};
		texture(sheets[kind % 4]);
		TextureFilm frames = new TextureFilm(texture, 12, 15);
		idle = new Animation(1, true);
		idle.frames(frames, 0, 0, 0, 1, 0, 0, 1, 1);
		run = new Animation(20, true);
		run.frames(frames, 2, 3, 4, 5, 6, 7);
		attack = new Animation(15, false);
		attack.frames(frames, 13, 14, 15, 0);
		die = new Animation(20, false);
		die.frames(frames, 8, 9, 10, 11, 12, 11);
		play(idle);
	}
}
'''

FILES.update({
    'Story': imports('actors.hero.Hero actors.hero.HeroClass') + STORY_SRC,
    'BramPage': imports(COMMON + 'items.journal.Guidebook windows.WndMessage com.watabou.utils.Bundle') + default(PAGE_SRC),
    'Adventurer': imports('actors.Char actors.hero.Hero actors.hero.HeroClass actors.mobs.npcs.NPC items.Gold '
                          'items.potions.PotionOfHealing scenes.GameScene sprites.CharSprite windows.WndMessage '
                          'windows.WndOptions com.watabou.noosa.Game com.watabou.utils.Bundle '
                          'com.watabou.utils.Callback') + NPC_SRC,
    'AdventurerSprite': imports('sprites.MobSprite com.watabou.noosa.TextureFilm') + SPRITE_SRC,
})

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

print('mod applied with story; typing window:', typed, '; default action:', has_default)
