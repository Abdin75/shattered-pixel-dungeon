import re
from pathlib import Path

BASE = Path('core/src/main/java/com/shatteredpixel/shatteredpixeldungeon')
ROOT = 'com.shatteredpixel.shatteredpixeldungeon'
HEAD = 'package ' + ROOT + ';\n\n'

def imports(names):
    return ''.join('import ' + (n if n.startswith(('com.watabou', 'com.badlogic', 'java.')) else ROOT + '.' + n) + ';\n'
                   for n in names.split()) + '\n'

WATCH = r'''public class TimeWatch {

	public static final int UNSET = 0, ETERNAL = 1, CHALLENGE = 2, STORY = 3, FORGOTTEN = 4;
	public static int mode = UNSET;
	public static int charges = 3;
	private static int uses = 0;
	private static int wound = 1;
	public static int paradox = 0;
	private static boolean met = false;
	private static int strikes = 0, erasedFloor = 1, deepest = 1, lastPower = -100;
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
		paradox = 0;
		met = false;
		strikes = 0;
		erasedFloor = 1;
		deepest = 1;
		lastPower = -100;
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
		b.put("watch_paradox", paradox);
		b.put("watch_strikes", strikes);
		b.put("watch_erased", erasedFloor);
		b.put("watch_deepest", deepest);
		b.put("watch_power", lastPower);
		b.put("watch_met", met);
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
		paradox = b.getInt("watch_paradox");
		strikes = b.getInt("watch_strikes");
		erasedFloor = b.getInt("watch_erased");
		deepest = b.getInt("watch_deepest");
		lastPower = b.getInt("watch_power");
		met = b.getBoolean("watch_met");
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
		if (Dungeon.depth > deepest) {
			int before = unlocked();
			deepest = Dungeon.depth;
			if (mode == STORY && unlocked() > before) {
				String[] names = {"stop time", "age your enemies", "erase an enemy"};
				GLog.p("The watch grows heavier. New power: " + names[unlocked() - 1] + ".");
			}
		}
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
		erasedFloor = Dungeon.depth;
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
		if (mode == STORY) {
			paradox(hero, 2);
			if (!met) WndWhiteRoom.open();
		}
		if (uses % 7 == 0) {
			Dungeon.level.drop(new TitanShard(), hero.pos).sprite.drop();
			GLog.p("The seventh loop: your other self left a gift at your feet.");
		}
	}

	public static void chooseMode() {
		Game.runOnRenderThread(new Callback() {
			@Override
			public void call() {
				GameScene.show(new WndTalk("الساعة", "ساعة غريبة تنتظرك. كيف تخدمك في هذا العالم؟ لا يمكن تغيير الاختيار.",
						"القصة", "دائمة بلا حدود", "تحدٍّ بشحنات") {
					@Override
					protected void onSelect(int index) {
						mode = index == 0 ? STORY : index == 1 ? ETERNAL : CHALLENGE;
						if (mode == STORY) GameScene.show(new WndTalk("الساعة الأولى", Story.intro(Dungeon.hero)));
					}
					@Override
					public void onBackPressed() {
						// a choice must be made
					}
				});
			}
		});
	}

	static void swear() {
		met = true;
	}

	static void forget() {
		met = true;
		mode = FORGOTTEN;
		ChronoWatch watch = Dungeon.hero.belongings.getItem(ChronoWatch.class);
		if (watch != null) watch.detach(Dungeon.hero.belongings.backpack);
		history.clear();
	}

	public static void openRewind() {
		if (mode == UNSET) {
			chooseMode();
		} else if (mode == STORY && !met) {
			WndWhiteRoom.open();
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
		if (mode == STORY && !met) {
			WndWhiteRoom.open();
			return;
		}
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

	static void hunters(Hero hero) {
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
		if (found > 0) GLog.w(Dungeon.depth < 11 ? "The Mages' Council has found you!"
				: Dungeon.depth < 21 ? "The Dwarf King's hunters are coming!" : "Something below opens its eye!");
	}

	private static int unlocked() {
		return deepest >= 11 ? 3 : deepest >= 7 ? 2 : 1;
	}

	public static void openPowers() {
		if (!met) {
			WndWhiteRoom.open();
			return;
		}
		if (turn() >= lastPower && turn() - lastPower < 30) {
			GLog.w("The gears are still hot. Wait " + (30 - turn() + lastPower) + " turns.");
			return;
		}
		String[] all = {"Stop time", "Age them", "Erase one"};
		GameScene.show(new WndOptions("Powers of the First Hour",
				"Every use tears time, and something notices. Paradox: " + paradox + "/6",
				Arrays.copyOf(all, unlocked())) {
			@Override
			protected void onSelect(int index) {
				unleash(index);
			}
		});
	}

	private static boolean great(Mob m) {
		return Char.hasProp(m, Char.Property.BOSS) || Char.hasProp(m, Char.Property.MINIBOSS);
	}

	// 0 = stop, 1 = age, 2 = erase. The Erased cannot be touched by any of them.
	private static void unleash(int power) {
		Hero hero = Dungeon.hero;
		int w = Dungeon.level.width();
		ArrayList<Mob> seen = new ArrayList<>();
		Mob nearest = null;
		for (Mob m : Dungeon.level.mobs) {
			if (m.alignment != Char.Alignment.ENEMY || !Dungeon.level.heroFOV[m.pos] || m instanceof ForgottenSelf) continue;
			if (power == 2 && great(m)) continue;
			seen.add(m);
			if (nearest == null || distance(m.pos, hero.pos, w) < distance(nearest.pos, hero.pos, w)) nearest = m;
		}
		if (nearest == null) {
			GLog.w("There is no one here that time can touch.");
			return;
		}
		if (power == 2) {
			CellEmitter.get(nearest.pos).burst(Speck.factory(Speck.STAR), 12);
			nearest.destroy();
			nearest.sprite.die();
		} else {
			for (Mob m : seen) {
				CellEmitter.get(m.pos).burst(Speck.factory(Speck.STAR), 7);
				if (power == 0) Buff.prolong(m, Paralysis.class, great(m) ? 2f : 5f);
				else if (!great(m)) m.damage(m.HP / 2 + 1, TimeWatch.class);
			}
		}
		GameScene.flash(0x8066CCFF);
		Sample.INSTANCE.play(Assets.Sounds.EVOKE);
		lastPower = turn();
		erasedFloor = Dungeon.depth;
		paradox(hero, power + 1);
		hero.spendAndNext(1f);
	}

	// too much paradox and someone finds you: your erased self, then hunters, in turn
	private static void paradox(Hero hero, int amount) {
		paradox += amount;
		if (paradox < 6) return;
		paradox -= 6;
		strikes++;
		if (strikes % 2 == 1) forgotten(hero);
		else hunters(hero);
	}

	private static void forgotten(Hero hero) {
		Level level = Dungeon.level;
		int w = level.width();
		for (int c = 0; c < level.length(); c++) {
			if (!level.passable[c] || distance(c, hero.pos, w) != 3 || Actor.findChar(c) != null) continue;
			ForgottenSelf self = new ForgottenSelf();
			self.setup(erasedFloor);
			self.pos = c;
			self.state = self.HUNTING;
			GameScene.add(self);
			self.beckon(hero.pos);
			WndTalk.open("أنت المَمْحُو", "تراه أمامك بوجهك: «رميتني في الطابق " + erasedFloor + ". أريد حياتي.»");
			return;
		}
	}

	// story mode: old pages at the start of each region, adventurers along the way
	private static void populate(Level level) {
		int d = Dungeon.depth;
		if (d == 6 || d == 11 || d == 16) {
			int cell = openCell(level, 2);
			if (cell != -1) {
				OldPage page = new OldPage();
				page.page = d / 5;
				level.drop(page, cell);
			}
		}
		if (d == 4) {
			int cell = openCell(level, 3);
			if (cell != -1) {
				Adventurer envoy = new Adventurer();
				envoy.kind = 4;
				envoy.pos = cell;
				level.mobs.add(envoy);
			}
		}
		if (d == 2 || d == 7 || d == 9 || d == 12 || d == 14 || d == 17 || d == 19) {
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
	private static final String AC_POWERS = "POWERS";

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
		if (TimeWatch.mode == TimeWatch.STORY) actions.add(AC_POWERS);
		return actions;
	}

	public String actionName(String action, Hero hero) {
		if (action.equals(AC_REWIND)) return "REWIND";
		if (action.equals(AC_ECHO)) return "ECHO ROOM";
		if (action.equals(AC_POWERS)) return "POWERS";
		return Messages.get(this, "ac_" + action);
	}

	@Override
	public void execute(Hero hero, String action) {
		super.execute(hero, action);
		if (action.equals(AC_REWIND)) TimeWatch.openRewind();
		else if (action.equals(AC_ECHO)) TimeWatch.echoRoom(hero);
		else if (action.equals(AC_POWERS)) TimeWatch.openPowers();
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
				+ " of 3 charges. Paradox " + TimeWatch.paradox + "/6: at 6, something finds you.";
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
			GameScene.show(new WndTalk("ورقة غريبة", TimeWatch.mode == TimeWatch.STORY ? Story.PAGES[0] : Story.NOTE));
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
    'TimeWatch': imports('actors.Actor actors.Char actors.buffs.Buff actors.buffs.MindVision actors.buffs.Paralysis effects.CellEmitter effects.Speck java.util.Arrays actors.hero.Hero actors.mobs.Mob '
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

	public static final String NOTE = "هذه المرة السابعة التي أكتب فيها هذه الورقة. الساعة تتذكر، وأنت لن تتذكر. "
			+ "العظام بجانبها عظامي، أو ستصير عظامك. لم أعد أعرف. لا تثق بالعقرب الأخير.";

	public static final String[] PAGES = {
		"أوقفتُ الزمن ومشيتُ بين جيش كامل. جعلتُ عملاقًا يشيخ حتى صار ترابًا. ثم رجعتُ مرة زائدة، "
				+ "فقابلتُ نفسي. كان له وجهي، وأراد حياتي.\n\n— من حملها قبلك",
		"كل وقت تسترده يترك خلفك شخصًا: أنت الذي عاشه. نسميهم المَمْحُوّين. "
				+ "الزمن لا يمسهم مرة أخرى، وهم لا يغفرون.",
		"يقول مجلس السحرة إنهم سيستعملونها بحكمة. أول أمنياتهم قائمة أسماء يريدون محوها، "
				+ "واسم صانع عصي عجوز قرب أعلاها.",
		"الملك يريد مدينته كما كانت. وما في القاع يريد العالم كما كان قبل أن يُقيَّد. "
				+ "من يملك الساعة الأولى يملك الأمس."
	};

	public static String intro(Hero hero) {
		String text = "تسمع دقات خافتة من مكان قريب في هذا الطابق.";
		if (hero.heroClass == HeroClass.MAGE) text += "\n\nمعلمك، صانع العصي العجوز، ترك مجلس السحرة "
				+ "ليلة عرفوا مكان هذه الساعة.";
		return text;
	}
}
'''

PAGE_SRC = r'''public class OldPage extends Item {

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
		if (action.equals(AC_READ)) GameScene.show(new WndTalk("ورقة ممزقة", Story.PAGES[page]));
	}

	@Override
	public boolean isUpgradable() { return false; }

	@Override
	public boolean isIdentified() { return true; }

	@Override
	public String name() { return "torn page"; }

	@Override
	public String desc() { return "Left by someone who held the watch before you."; }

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

	// English names for the game's own screens, Arabic ones for the talk windows
	private static final String[] NAMES = {"Sella the huntress", "Dorran the warrior", "Nim the rogue",
			"Ilse the duelist", "Vael, envoy of the Council"};
	private static final String[] ARABIC = {"سيلا الصيادة", "دوران المحارب", "نيم اللص", "إلسا المبارزة",
			"فيلا، مبعوثة المجلس"};
	private static final String[] WHO = {
		"نزلتُ من أجل ذهب الأقزام. الآن أريد فقط أن أرى السماء.",
		"كنت حارس مدينة. قائدي نزل ولم يعد، فها أنا هنا.",
		"أفتح الأقفال. بعضها كان يجب أن يبقى مقفلًا.",
		"أبحث عمّن يهزمني. حتى الآن لم يقترب من ذلك إلا الدَّرَج."
	};
	private static final String[] NEWS = {
		"مجلس السحرة يسمع الدقات في نومه. صاروا لا ينامون كثيرًا.",
		"رجل استعمل ساعة كهذه كثيرًا حتى قابل نفسه. خرج منهما واحد فقط.",
		"آلة الكهوف لها أمر واحد: أن تجد الساعة الأولى.",
		"ملك الأقزام يريد مدينته كما كانت تمامًا.",
		"شيء في القاع يعدّ بالمقلوب."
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
		if (kind == 4) {
			envoy(hero);
			return;
		}
		int power = 0;
		if (hero.belongings.weapon() != null) power += hero.belongings.weapon().level();
		if (hero.belongings.armor() != null) power += hero.belongings.armor().level();

		if (power >= 15) {
			Dungeon.level.drop(new Gold(50 + 20 * Dungeon.depth), pos).sprite.drop();
			Dungeon.level.drop(new PotionOfHealing(), pos).sprite.drop();
			GameScene.show(new WndTalk(ARABIC[kind],
					"يا للسماء... لا ينبغي لأحد أن يحمل قوة كهذه. خذ كل ما معي، ودعني أذهب!"));
			leave();
			return;
		}

		String hello = "روح أخرى هنا! اجلس لحظة.";
		if (power >= 6) {
			hello = "انظر إلى هذا العتاد! لم أرَ مثله من قبل.";
			if (!gifted) {
				gifted = true;
				Dungeon.level.drop(new PotionOfHealing(), hero.pos).sprite.drop();
				hello += " خذ هذا، ستستعمله أفضل مني.";
			}
		}
		final boolean mage = hero.heroClass == HeroClass.MAGE;
		String[] options = mage
				? new String[]{"من أنت؟", "ما الأخبار؟", "مجلس السحرة؟", "وداعًا"}
				: new String[]{"من أنت؟", "ما الأخبار؟", "وداعًا"};
		GameScene.show(new WndTalk(ARABIC[kind], hello, options) {
			@Override
			protected void onSelect(int index) {
				if (index == 0) GameScene.show(new WndTalk(ARABIC[kind], WHO[kind]));
				else if (index == 1) GameScene.show(new WndTalk(ARABIC[kind], NEWS[Math.min(4, (Dungeon.depth - 1) / 5)]));
				else if (index == 2 && mage) GameScene.show(new WndTalk(ARABIC[kind],
						"صانع عصي عجوز تركهم، ولم يسامحوه أبدًا. إن كنت تلميذه فاحذر."));
			}
		});
	}

	// a real choice: give the watch away, or keep it and be hunted
	private void envoy(final Hero hero) {
		GameScene.show(new WndTalk(ARABIC[4], "سلّمني الساعة ونجعلك قويًا. ارفض، وسنأخذها من جسدك.",
				"خذوها", "أرفض", "ماذا ستفعلون بها؟") {
			@Override
			protected void onSelect(int index) {
				if (index == 0) {
					give(hero);
				} else if (index == 1) {
					leave();
					TimeWatch.hunters(hero);
				} else {
					GameScene.show(new WndTalk(ARABIC[4], "نصحح أخطاءنا. كلها. ثم نصحح من يتذكرها."));
				}
			}
		});
	}

	private void give(Hero hero) {
		ChronoWatch watch = hero.belongings.getItem(ChronoWatch.class);
		if (watch == null) {
			GameScene.show(new WndTalk(ARABIC[4], "أنت لا تملكها أصلًا."));
			return;
		}
		watch.detach(hero.belongings.backpack);
		for (int i = 0; i < 3; i++) {
			if (hero.belongings.weapon() != null) hero.belongings.weapon().upgrade();
			if (hero.belongings.armor() != null) hero.belongings.armor().upgrade();
		}
		String text = "قرار حكيم. عتادك أقوى الآن.";
		if (hero.heroClass == HeroClass.MAGE) text += "\n\nثم تتذكر معلمك العجوز، فتبرد يداك.";
		GameScene.show(new WndTalk(ARABIC[4], text));
		leave();
	}

	private void leave() {
		destroy();
		sprite.die();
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
		String[] sheets = {Assets.Sprites.HUNTRESS, Assets.Sprites.WARRIOR, Assets.Sprites.ROGUE, Assets.Sprites.DUELIST,
				Assets.Sprites.MAGE};
		texture(sheets[kind % 5]);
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
    'OldPage': imports(COMMON + 'items.journal.Guidebook windows.WndMessage com.watabou.utils.Bundle') + default(PAGE_SRC),
    'Adventurer': imports('actors.Char actors.hero.Hero actors.hero.HeroClass actors.mobs.npcs.NPC items.Gold '
                          'items.potions.PotionOfHealing scenes.GameScene sprites.CharSprite windows.WndMessage '
                          'windows.WndOptions com.watabou.noosa.Game com.watabou.utils.Bundle '
                          'com.watabou.utils.Callback') + NPC_SRC,
    'AdventurerSprite': imports('sprites.MobSprite com.watabou.noosa.TextureFilm') + SPRITE_SRC,
})


SELF_SRC = r'''public class ForgottenSelf extends Mob {

	public int floor = 1;

	{
		spriteClass = ForgottenSprite.class;
		state = HUNTING;
		maxLvl = 30;
		immunities.add(Paralysis.class);
	}

	void setup(int from) {
		floor = from;
		HP = HT = 18 + 7 * Dungeon.depth;
		EXP = 2 + Dungeon.depth / 2;
	}

	@Override
	public String name() { return "your erased self"; }

	public String description() { return "It has your face. It remembers floor " + floor + ", where you threw it away."; }

	@Override
	public int damageRoll() { return Random.NormalIntRange(1 + Dungeon.depth / 2, 5 + Dungeon.depth); }

	@Override
	public int attackSkill(Char target) { return 10 + Dungeon.depth; }

	@Override
	public int defenseSkill(Char enemy) { return 4 + Dungeon.depth; }

	@Override
	public int drRoll() { return super.drRoll() + Random.NormalIntRange(0, 1 + Dungeon.depth / 4); }

	@Override
	public void die(Object cause) {
		super.die(cause);
		TimeWatch.paradox = 0;
		Dungeon.level.drop(new Gold(20 + 5 * Dungeon.depth), pos).sprite.drop();
		GLog.p("Your other self fades. He looks relieved.");
	}

	@Override
	public void storeInBundle(Bundle bundle) {
		super.storeInBundle(bundle);
		bundle.put("floor", floor);
	}

	@Override
	public void restoreFromBundle(Bundle bundle) {
		super.restoreFromBundle(bundle);
		floor = bundle.getInt("floor");
	}
}
'''

SELFSPRITE_SRC = r'''public class ForgottenSprite extends AdventurerSprite {

	public ForgottenSprite() {
		super(sheetOfHero());
		hardlight(0.55f, 0.3f, 0.85f);
	}

	private static int sheetOfHero() {
		HeroClass c = Dungeon.hero.heroClass;
		if (c == HeroClass.HUNTRESS) return 0;
		if (c == HeroClass.ROGUE) return 2;
		if (c == HeroClass.DUELIST) return 3;
		if (c == HeroClass.MAGE) return 4;
		return 1;
	}

	public void resetColor() {
		super.resetColor();
		hardlight(0.55f, 0.3f, 0.85f);
	}
}
'''

FILES.update({
    'ForgottenSelf': imports('actors.Char actors.buffs.Paralysis actors.mobs.Mob items.Gold utils.GLog '
                             'com.watabou.utils.Bundle com.watabou.utils.Random') + SELF_SRC,
    'ForgottenSprite': imports('actors.hero.HeroClass') + SELFSPRITE_SRC,
})


TALK_SRC = r'''public class WndTalk extends Window {

	private static final int W = 130;
	private final ArrayList<SmartTexture> textures = new ArrayList<>();

	public WndTalk(String speaker, String text, String... options) {
		super();
		float y = 2;
		y = put(Arabic.text(speaker, W, 8, 0xFFFFDD55), 0, y) + 3;
		y = put(Arabic.text(text, W, 7, 0xFFFFFFFF), 0, y) + 5;
		String[] labels = options.length > 0 ? options : new String[]{"حسنًا"};
		for (int i = 0; i < labels.length; i++) {
			final int index = i;
			RedButton button = new RedButton("") {
				@Override
				protected void onClick() {
					WndTalk.this.hide();
					WndTalk.this.onSelect(index);
				}
			};
			button.setRect(0, y, W, 18);
			add(button);
			put(Arabic.text(labels[i], W - 8, 7, 0xFFFFFFFF), 4, y + 4);
			y += 20;
		}
		resize(W, (int) y);
	}

	private float put(Image image, float x, float y) {
		if (image == null) return y;
		image.x = x;
		image.y = y;
		add(image);
		textures.add(image.texture);
		return y + image.height();
	}

	protected void onSelect(int index) {}

	@Override
	public void destroy() {
		super.destroy();
		for (SmartTexture t : textures) t.delete();
	}

	public static void open(final String speaker, final String text) {
		Game.runOnRenderThread(new Callback() {
			@Override
			public void call() {
				GameScene.show(new WndTalk(speaker, text));
			}
		});
	}
}
'''

ROOM_SRC = r'''public class WndWhiteRoom extends Window {

	private static final String[] LINES = {
		"مرحبًا... يبدو أنك جديد هنا، أليس كذلك؟",
		"...\nهل أنت أبكم؟ لماذا لا تتكلم؟",
		".....\nعلى العموم، أنت هنا لأنك استعملت تلك الساعة التي تحملها. أجل، تلك.",
		"إنها تعرف قوى عملاقة، ومن شدتها يرغب فيها الجميع.",
		"أنا واحد من مجلس الأبطال الأعلى، ومهمتنا الحفاظ عليها بأي ثمن.",
		"وأنت من يملكها الآن، وأمامك خياران: تُمحى كل ذكرياتك عن هذا وتعود إلى ما كنت تفعله، "
				+ "أو تقسم على حمايتها وتنال قواها.",
		"لكن احذر: ملك الأقزام سيفعل المستحيل ليحصل عليها. سمعت أنه إن ربطها بتلك التميمة التي يملكها "
				+ "سيتحكم بالزمن كله.",
		"أعرف... غباء آخر. لكن الأفضل أن نحتاط ونتأكد أن يديه لن تلمسها أبدًا.\nإذن، ما رأيك؟"
	};

	private final ArrayList<SmartTexture> textures = new ArrayList<>();

	public static void open() {
		Game.runOnRenderThread(new Callback() {
			@Override
			public void call() {
				Sample.INSTANCE.play(Assets.Sounds.TELEPORT);
				GameScene.show(new WndWhiteRoom(0));
			}
		});
	}

	public WndWhiteRoom(int line) {
		super();
		int width = (int) (Game.width / (float) PixelScene.defaultZoom);
		int height = (int) (Game.height / (float) PixelScene.defaultZoom);
		resize(width, height);
		ColorBlock white = new ColorBlock(width + 40, height + 40, 0xFFFFFFFF);
		white.x = -20;
		white.y = -20;
		add(white);

		int w = Math.min(130, width - 20);
		float left = (width - w) / 2f;
		float y = height * 0.08f;
		Image guide = GuideArt.image();
		guide.scale.set(3);
		guide.x = (width - guide.width()) / 2;
		guide.y = y;
		add(guide);
		textures.add(guide.texture);
		y += guide.height() + 4;
		y = put(Arabic.text("كلود", w, 9, 0xFF14507A), left, y) + 6;
		put(Arabic.text(LINES[line], w, 8, 0xFF202020), left, y);

		float bottom = height - 30;
		if (line < LINES.length - 1) {
			button(left, bottom - 20, w, "...", line + 1);
		} else {
			button(left, bottom - 42, w, "أقسم على حمايتها", -1);
			button(left, bottom - 20, w, "امحُ ذاكرتي", -2);
		}
	}

	private void button(float x, float y, float w, String text, final int choice) {
		RedButton button = new RedButton("") {
			@Override
			protected void onClick() {
				WndWhiteRoom.this.hide();
				WndWhiteRoom.this.pick(choice);
			}
		};
		button.setRect(x, y, w, 18);
		add(button);
		put(Arabic.text(text, w - 8, 7, 0xFFFFFFFF), x + 4, y + 4);
	}

	// a number is the next line; -1 swears the oath, -2 forgets everything
	private void pick(int choice) {
		if (choice >= 0) {
			GameScene.show(new WndWhiteRoom(choice));
		} else if (choice == -1) {
			TimeWatch.swear();
			GameScene.show(new WndTalk("كلود", "جيد. قواها لك الآن. استعملها بحذر، ففي كل مرة تمزق فيها الزمن سيشعر أحد ما."));
		} else {
			TimeWatch.forget();
			GameScene.show(new WndTalk("...", "تفتح عينيك في الممر. يدك فارغة، ولا تتذكر لماذا توقفت."));
		}
	}

	private float put(Image image, float x, float y) {
		if (image == null) return y;
		image.x = x;
		image.y = y;
		add(image);
		textures.add(image.texture);
		return y + image.height();
	}

	@Override
	public void onBackPressed() {
		// no leaving without an answer
	}

	@Override
	public void destroy() {
		super.destroy();
		for (SmartTexture t : textures) t.delete();
	}
}
'''

GUIDE_SRC = r'''public class GuideArt {

	private static final String[] ROWS = {
		"......KKKK......", ".....K....K.....", "....KKKKKKKK....", "...KCCCCCCCCK...", "...KCWWCCWWCK...",
		"...KCWKCCKWCK...", "...KCCCCCCCCK...", "...KCCCWWCCCK...", "....KKKKKKKK....", ".......KK.......",
		".....BBGGBB.....", "...BBBBGGBBBB...", "..BBBBBGGBBBBB..", "..BB.BBGGBB.BB..", "..BB.BBGGBB.BB..",
		"..CC.BBGGBB.CC..", ".....BBGGBB.....", "....BBBGGBBB....", "....BBBGGBBB....", "...GGGGGGGGGG...",
		".....DD..DD.....", ".....DD..DD.....", "....DDD..DDD...."
	};

	private static int color(char c) {
		switch (c) {
			case 'K': return 0x1B2A49FF;
			case 'C': return 0x3FD0E0FF;
			case 'W': return 0xF4FFFFFF;
			case 'B': return 0x234A7AFF;
			case 'G': return 0xE0B84AFF;
			case 'D': return 0x20202CFF;
			default: return 0;
		}
	}

	public static Image image() {
		Pixmap pixels = new Pixmap(16, ROWS.length, Pixmap.Format.RGBA8888);
		for (int y = 0; y < ROWS.length; y++) {
			for (int x = 0; x < 16; x++) pixels.drawPixel(x, y, color(ROWS[y].charAt(x)));
		}
		return new Image(new SmartTexture(pixels));
	}
}
'''

ARABIC_SRC = r'''public class Arabic {

	// the phone draws the text, so Arabic letters join and read right to left
	public static Image text(String text, float width, float size, int argb) {
		int zoom = PixelScene.defaultZoom;
		try {
			byte[] png = (byte[]) Class.forName("__PAINTER__")
					.getMethod("paint", String.class, int.class, float.class, int.class)
					.invoke(null, text, (int) (width * zoom), size * zoom, argb);
			Image image = new Image(new SmartTexture(new Pixmap(png, 0, png.length)));
			image.scale.set(1f / zoom);
			return image;
		} catch (Exception e) {
			ShatteredPixelDungeon.reportException(e);
			return null;
		}
	}
}
'''

PAINTER_SRC = r'''package __PKG__;

import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.text.Layout;
import android.text.StaticLayout;
import android.text.TextPaint;

import java.io.ByteArrayOutputStream;

public class ArabicPainter {

	public static byte[] paint(String text, int width, float size, int color) {
		TextPaint paint = new TextPaint(TextPaint.ANTI_ALIAS_FLAG);
		paint.setTextSize(size);
		paint.setColor(color);
		StaticLayout layout = new StaticLayout(text, paint, width, Layout.Alignment.ALIGN_CENTER, 1.1f, 0f, true);
		Bitmap bitmap = Bitmap.createBitmap(width, Math.max(1, layout.getHeight()), Bitmap.Config.ARGB_8888);
		layout.draw(new Canvas(bitmap));
		ByteArrayOutputStream out = new ByteArrayOutputStream();
		bitmap.compress(Bitmap.CompressFormat.PNG, 100, out);
		bitmap.recycle();
		return out.toByteArray();
	}
}
'''

launchers = list(Path('android/src').rglob('AndroidLauncher.java'))
if not launchers:
    raise SystemExit('AndroidLauncher.java not found')
package = re.search(r'^package\s+([\w.]+);', launchers[0].read_text(encoding='utf-8'), re.M).group(1)
(launchers[0].parent / 'ArabicPainter.java').write_text(PAINTER_SRC.replace('__PKG__', package), encoding='utf-8')
rules = Path('android/proguard-rules.pro')
if rules.exists():
    # keeps the painter if the build ever strips unused classes
    rules.write_text(rules.read_text(encoding='utf-8') + '\n-keep class ' + package + '.ArabicPainter { *; }\n', encoding='utf-8')

NOOSA = 'com.watabou.noosa.Game com.watabou.noosa.Image com.watabou.gltextures.SmartTexture '
FILES.update({
    'WndTalk': imports(NOOSA + 'scenes.GameScene ui.RedButton ui.Window com.watabou.utils.Callback java.util.ArrayList') + TALK_SRC,
    'WndWhiteRoom': imports(NOOSA + 'scenes.GameScene scenes.PixelScene ui.RedButton ui.Window com.watabou.noosa.ColorBlock '
                            'com.watabou.noosa.audio.Sample com.watabou.utils.Callback java.util.ArrayList') + ROOM_SRC,
    'GuideArt': imports('com.watabou.noosa.Image com.watabou.gltextures.SmartTexture com.badlogic.gdx.graphics.Pixmap') + GUIDE_SRC,
    'Arabic': imports('scenes.PixelScene com.watabou.noosa.Image com.watabou.gltextures.SmartTexture com.badlogic.gdx.graphics.Pixmap')
              + ARABIC_SRC.replace('__PAINTER__', package + '.ArabicPainter'),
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
