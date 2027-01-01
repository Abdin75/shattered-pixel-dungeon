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
	private static int roomMove = 0, returnPos = 0, returnHP = 0;
	private static boolean greetedRoom = false, wake = false, ratSeen = false;
	private static boolean ratAgain = false, lanternTold = false, sceneDone = false, cityRun = false;
	public static boolean cityStart = false;
	private static int flames = 0, trialDepth = 3, ratTurn = 0, disturbed = 0;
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
		ratSeen = false;
		ratAgain = false;
		lanternTold = false;
		sceneDone = false;
		flames = 0;
		trialDepth = 3;
		ratTurn = 0;
		disturbed = 0;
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
		cityRun = cityStart;
		if (cityRun) {
			mode = STORY;
			trialDepth = 99;
		}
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
		b.put("watch_return", returnPos);
		b.put("watch_hp", returnHP);
		b.put("watch_rat", ratSeen);
		b.put("watch_ratagain", ratAgain);
		b.put("watch_ratturn", ratTurn);
		b.put("watch_told", lanternTold);
		b.put("watch_scene", sceneDone);
		b.put("watch_cityrun", cityRun);
		b.put("watch_flames", flames);
		b.put("watch_trial", trialDepth);
		b.put("watch_noise", disturbed);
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
		returnPos = b.getInt("watch_return");
		returnHP = b.getInt("watch_hp");
		ratSeen = b.getBoolean("watch_rat");
		ratAgain = b.getBoolean("watch_ratagain");
		ratTurn = b.getInt("watch_ratturn");
		lanternTold = b.getBoolean("watch_told");
		sceneDone = b.getBoolean("watch_scene");
		cityRun = b.getBoolean("watch_cityrun");
		flames = b.getInt("watch_flames");
		trialDepth = b.getInt("watch_trial");
		disturbed = b.getInt("watch_noise");
	}

	private static int turn() {
		TimeTicker t = Dungeon.hero.buff(TimeTicker.class);
		return t == null ? 0 : t.turns;
	}

	// called each time the hero waits for input
	public static synchronized void record() {
		Hero hero = Dungeon.hero;
		if (pending != null || roomMove != 0 || hero == null || !hero.isAlive() || CityScene.active()) return;
		if (Dungeon.branch == WhiteRoomLevel.BRANCH) {
			if (!greetedRoom) {
				greetedRoom = true;
				WndTalk.open("...", met ? "يمتلئ البصر نورًا، وتجد نفسك بين البياض من جديد."
						: "فجأة لا جدران مظلمة. مكان أبيض، وفي آخره صوتان يتجادلان. امشِ نحوهما.");
			}
			return;
		}
		if (cityRun && !met) {
			// the city story begins in the white room
			if (hero.belongings.getItem(ChronoWatch.class) == null) new ChronoWatch().collect();
			enterRoom();
			return;
		}
		if (wake) {
			wake = false;
			WndTalk.open("...", "تفتح عينيك في الممر. يدك فارغة، ولا تتذكر لماذا توقفت.");
		}
		// never near death in the city: the ambush comes before the King
		if (mode == STORY && met && !sceneDone && Dungeon.depth == 19) {
			sceneDone = true;
			CityScene.start(true);
			return;
		}
		if (mode == STORY && met) {
			// checked in the bag, so a rewind can never lose the lantern
			if (hero.belongings.getItem(WayLantern.class) == null) {
				WayLantern lantern = new WayLantern();
				if (!lantern.collect()) Dungeon.level.drop(lantern, hero.pos).sprite.drop();
			}
			if (!lanternTold) {
				lanternTold = true;
				WndTalk.open("فانوس الطريق", "في حقيبتك فانوس فارغ. املأه بثلاث شعلات لتعود إلى المكان الأبيض.");
			}
			if (Dungeon.depth >= 6) flame(2);
		}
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
		if (ratSeen && pending.turn <= ratTurn) ratAgain = true;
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
		if (roomMove != 0) {
			moveRoom();
			return;
		}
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

	private static boolean dwarfish(Object cause) {
		if (cause == null) return false;
		String name = cause.getClass().getSimpleName();
		return name.equals("Ghoul") || name.equals("Warlock") || name.equals("Monk")
				|| name.equals("Senior") || name.equals("DarkBolt");
	}

	public static boolean saveFromDeath(Hero hero, Object cause) {
		if (CityScene.active()) {
			hero.HP = 1;
			return true;
		}
		// the last blow of a dwarf in their city: Claude steps in, before the watch does
		if (pending == null && mode == STORY && met && !sceneDone && Dungeon.branch == 0
				&& Dungeon.depth >= 16 && Dungeon.depth <= 19 && dwarfish(cause)) {
			sceneDone = true;
			hero.HP = 1;
			CityScene.freezeAll();
			CityScene.start(false);
			return true;
		}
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
			if (!met) enterRoom();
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
						mode = index == 1 ? ETERNAL : index == 2 ? CHALLENGE : STORY;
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
		leaveRoom();
	}

	static void forget() {
		met = true;
		mode = FORGOTTEN;
		ChronoWatch watch = Dungeon.hero.belongings.getItem(ChronoWatch.class);
		if (watch != null) watch.detach(Dungeon.hero.belongings.backpack);
		history.clear();
		wake = true;
		leaveRoom();
	}

	// the real Rat King on floor 5 knows the face he saw across the chess board
	public static void ratRemembers(Char c) {
		if (c != Dungeon.hero || !met || (ratSeen && !ratAgain)) return;
		final boolean again = ratAgain;
		ratSeen = true;
		ratAgain = false;
		ratTurn = turn();
		Game.runOnRenderThread(new Callback() {
			@Override
			public void call() { Chat.rat(mode != FORGOTTEN, again); }
		});
	}

	public static boolean returning() {
		return met;
	}

	static void leave() {
		leaveRoom();
	}

	public static int flameCount() {
		return Integer.bitCount(flames);
	}

	// 0 and 1 are the two shadows, 2 is the master of the sewers
	static void flame(int id) {
		if ((flames & (1 << id)) != 0) return;
		flames |= 1 << id;
		WndTalk.open("فانوس الطريق", "اشتعلت شعلة! الشعلات: " + flameCount() + " من 3.");
	}

	public static void shine() {
		if (Dungeon.branch == WhiteRoomLevel.BRANCH) {
			disturb();
		} else if (flameCount() < 3) {
			String hint = "";
			if ((flames & 4) == 0) hint += " اهزم سيد المجاري في الطابق الخامس.";
			if ((flames & 3) != 3) hint += " وظلال التجربة تنتظرك في الطوابق القادمة.";
			WndTalk.open("فانوس الطريق", "الشعلات: " + flameCount() + " من 3." + hint);
		} else {
			enterRoom();
		}
	}

	private static void disturb() {
		disturbed++;
		PixelScene.shake(2, 0.6f);
		GameScene.flash(0x40FFFFFF);
		final int times = disturbed;
		Game.runOnRenderThread(new Callback() {
			@Override
			public void call() { Chat.disturbed(times); }
		});
	}

	public static boolean cityRun() {
		return cityRun;
	}

	static void goCity() {
		met = true;
		roomMove = 3;
		reload();
	}

	// a hero who could have walked to the city on foot
	private static void veteran(Hero hero) {
		hero.lvl = 22;
		hero.updateHT(true);
		hero.HP = hero.HT;
		hero.STR += 5;
		for (int i = 0; i < 6; i++) {
			if (hero.belongings.weapon() != null) hero.belongings.weapon().upgrade();
			if (hero.belongings.armor() != null) hero.belongings.armor().upgrade();
		}
		for (int i = 0; i < 4; i++) new PotionOfHealing().collect();
	}

	private static void enterRoom() {
		if (pending != null || roomMove != 0) return;
		roomMove = 1;
		greetedRoom = false;
		reload();
	}

	private static void leaveRoom() {
		roomMove = 2;
		reload();
	}

	private static void reload() {
		Game.runOnRenderThread(new Callback() {
			@Override
			public void call() {
				InterlevelScene.mode = InterlevelScene.Mode.CONTINUE;
				Game.switchScene(InterlevelScene.class);
			}
		});
	}

	// the floor is saved untouched in its own file while you visit a side branch
	private static void moveRoom() {
		int move = roomMove;
		roomMove = 0;
		try {
			Dungeon.saveAll();
			if (move == 1) {
				returnPos = Dungeon.hero.pos;
				returnHP = Dungeon.hero.HP;
				Dungeon.level = null;
				Actor.clear();
				Dungeon.branch = WhiteRoomLevel.BRANCH;
				Level room = new WhiteRoomLevel();
				room.create();
				Dungeon.switchLevel(room, room.entrance());
			} else if (move == 3) {
				veteran(Dungeon.hero);
				history.clear();
				Dungeon.depth = 19;
				Dungeon.branch = 0;
				Dungeon.level = null;
				Actor.clear();
				Level city = Dungeon.newLevel();
				Dungeon.switchLevel(city, -1);
			} else {
				if (returnHP > 0) Dungeon.hero.HP = returnHP;
				Dungeon.branch = 0;
				Level floor = Dungeon.loadLevel(GamesInProgress.curSlot);
				Dungeon.switchLevel(floor, returnPos);
			}
		} catch (Exception e) {
			ShatteredPixelDungeon.reportException(e);
		}
	}

	public static void openRewind() {
		if (Dungeon.branch == WhiteRoomLevel.BRANCH) {
			disturb();
			return;
		}
		if (mode == UNSET) {
			chooseMode();
		} else if (mode == STORY && !met) {
			enterRoom();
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
		if (Dungeon.branch == WhiteRoomLevel.BRANCH) {
			disturb();
			return;
		}
		if (mode == STORY && !met) {
			enterRoom();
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
		if (Dungeon.branch == WhiteRoomLevel.BRANCH) {
			disturb();
			return;
		}
		if (!met) {
			enterRoom();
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
			if (m.alignment != Char.Alignment.ENEMY || !Dungeon.level.heroFOV[m.pos] || m instanceof ForgottenSelf || m instanceof TrialGuard) continue;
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
		if (met && (flames & 3) != 3 && !Dungeon.bossLevel() && d >= trialDepth) {
			int cell = openCell(level, 8);
			if (cell == -1) cell = openCell(level, 3);
			if (cell != -1) {
				TrialGuard guard = new TrialGuard();
				guard.setup((flames & 1) == 0 ? 0 : 1, d);
				guard.pos = cell;
				level.mobs.add(guard);
				trialDepth = d + 4;
			}
		}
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
                         'scenes.InterlevelScene scenes.PixelScene utils.GLog windows.WndOptions windows.WndMessage com.watabou.noosa.Game '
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

	private static final int W = 128;
	private static final float SIZE = 8.5f;
	private final ArrayList<SmartTexture> textures = new ArrayList<>();
	private final String[] words;
	private Image body, face;
	private String faceName;
	private boolean mouth = false;
	private int shown = 1;
	private float wait = 0, auto = 0, waited = 0;

	public WndTalk(String speaker, String text, String... options) {
		super();
		words = text.split(" ");
		float y = 2;
		faceName = faceOf(speaker);
		if (faceName != null) {
			try {
				face = new Image("sprites/portrait_" + faceName + "_0.png");
			} catch (Exception e) {
				ShatteredPixelDungeon.reportException(e);
			}
		}
		if (face != null) {
			// portrait at the side, name next to it, the words underneath
			face.scale.set(2);
			face.x = W - face.width();
			face.y = 1;
			add(face);
			put(Arabic.text(speaker, W - 38, 10, 0xFFFFDD55), 0, 10);
			y = face.height() + 5;
		} else if (speaker.length() > 0) {
			y = put(Arabic.text(speaker, W, 9.5f, 0xFFFFDD55), 0, y) + 4;
		}

		SmartTexture whole = Arabic.picture(text, W, SIZE, 0xFFFFFFFF, false);
		float height = 0;
		if (whole != null) {
			height = Arabic.image(whole).height();
			whole.delete();
		}
		body = Arabic.image(Arabic.picture(words[0], W, SIZE, 0xFFFFFFFF, false));
		if (body != null) {
			body.x = 0;
			body.y = y;
			add(body);
		}
		y += height + 6;

		String[] labels = options.length > 0 ? options : new String[]{"حسنًا"};
		for (int i = 0; i < labels.length; i++) {
			final int index = i;
			RedButton button = new RedButton("") {
				@Override
				protected void onClick() {
					WndTalk.this.press(index);
				}
			};
			button.setRect(0, y, W, 18);
			add(button);
			put(Arabic.text(labels[i], W - 8, 8, 0xFFFFFFFF), 4, y + 3);
			y += 20;
		}
		resize(W, (int) y);
		// sit at the bottom so the scene stays visible above
		camera.y = (int) (Game.height - camera.screenHeight() - 3 * camera.zoom);
		try {
			java.lang.reflect.Field shade = Window.class.getDeclaredField("shadow");
			shade.setAccessible(true);
			((Gizmo) shade.get(this)).visible = false;
		} catch (Exception e) {
			ShatteredPixelDungeon.reportException(e);
		}
	}

	private static String faceOf(String speaker) {
		if (speaker.equals("كلود")) return "claude";
		if (speaker.equals("ملك الجرذان")) return "rat";
		if (speaker.equals("القرصان")) return "pirate";
		if (speaker.equals("التاجر")) return "merchant";
		if (speaker.equals("المؤرخة")) return "scribe";
		return null;
	}

	// go on by itself, for moments in a cutscene
	public WndTalk auto(float seconds) {
		auto = seconds;
		return this;
	}

	private void press(int index) {
		if (body != null && shown < words.length) {
			reveal(words.length);
			return;
		}
		hide();
		onSelect(index);
	}

	@Override
	public void update() {
		super.update();
		if (body == null || shown >= words.length) {
			talk(false);
			if (auto > 0) {
				waited += Game.elapsed;
				if (waited >= auto) {
					auto = 0;
					press(0);
				}
			}
			return;
		}
		wait += Game.elapsed;
		if (wait > 0.17f) {
			wait = 0;
			reveal(shown + 1);
			talk(!mouth);
		}
	}

	private void talk(boolean open) {
		if (face == null || open == mouth) return;
		mouth = open;
		face.texture("sprites/portrait_" + faceName + (open ? "_1.png" : "_0.png"));
	}

	private void reveal(int count) {
		shown = count;
		StringBuilder part = new StringBuilder(words[0]);
		for (int i = 1; i < count; i++) part.append(' ').append(words[i]);
		SmartTexture next = Arabic.picture(part.toString(), W, SIZE, 0xFFFFFFFF, false);
		if (next == null) return;
		body.texture.delete();
		body.texture(next);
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
		if (body != null) body.texture.delete();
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



ARABIC_SRC = r'''public class Arabic {

	// the phone draws the text, so Arabic letters join and read right to left
	public static SmartTexture picture(String text, float width, float size, int argb, boolean center) {
		int zoom = PixelScene.defaultZoom;
		try {
			byte[] png = (byte[]) Class.forName("__PAINTER__")
					.getMethod("paint", String.class, int.class, float.class, int.class, boolean.class)
					.invoke(null, text, (int) (width * zoom), size * zoom, argb, center);
			return new SmartTexture(new Pixmap(png, 0, png.length));
		} catch (Exception e) {
			ShatteredPixelDungeon.reportException(e);
			return null;
		}
	}

	public static Image image(SmartTexture picture) {
		if (picture == null) return null;
		Image image = new Image(picture);
		image.scale.set(1f / PixelScene.defaultZoom);
		return image;
	}

	public static Image text(String text, float width, float size, int argb) {
		return image(picture(text, width, size, argb, true));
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

	public static byte[] paint(String text, int width, float size, int color, boolean center) {
		TextPaint paint = new TextPaint(TextPaint.ANTI_ALIAS_FLAG);
		paint.setTextSize(size);
		paint.setColor(color);
		Layout.Alignment side = center ? Layout.Alignment.ALIGN_CENTER : Layout.Alignment.ALIGN_NORMAL;
		StaticLayout layout = new StaticLayout(text, paint, width, side, 1.15f, 0f, true);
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
    'WndTalk': imports(NOOSA + 'scenes.GameScene scenes.PixelScene com.watabou.noosa.Gizmo ui.RedButton ui.Window com.watabou.utils.Callback java.util.ArrayList') + TALK_SRC,
    'Arabic': imports('scenes.PixelScene com.watabou.noosa.Image com.watabou.gltextures.SmartTexture com.badlogic.gdx.graphics.Pixmap')
              + ARABIC_SRC.replace('__PAINTER__', package + '.ArabicPainter'),
})


LEVEL_SRC = r'''public class WhiteRoomLevel extends Level {

	public static final int BRANCH = 7;

	{
		color1 = 0xDDDDEE;
		color2 = 0xFFFFFF;
		viewDistance = 12;
	}

	@Override
	public String tilesTex() { return "environment/tiles_white.png"; }

	@Override
	public String waterTex() { return Assets.Environment.WATER_HALLS; }

	@Override
	protected boolean build() {
		setSize(11, 17);
		for (int y = 1; y < 16; y++) {
			for (int x = 1; x < 10; x++) map[y * width() + x] = Terrain.EMPTY;
		}
		for (int i = 0; i < length(); i++) visited[i] = mapped[i] = true;
		transitions.add(new LevelTransition(this, 14 * width() + 5, LevelTransition.Type.REGULAR_ENTRANCE));
		return true;
	}

	@Override
	public Mob createMob() { return null; }

	@Override
	protected void createMobs() {
		seat(new Guide(), 4, 4);
		seat(new ChessTable(), 5, 4);
		seat(new ChessRat(), 6, 4);
		if (TimeWatch.returning()) seat(new Chronicler(), 3, 6);
	}

	private void seat(Mob mob, int x, int y) {
		mob.pos = y * width() + x;
		mobs.add(mob);
	}

	@Override
	protected void createItems() {}

	@Override
	public Actor addRespawner() { return null; }

	@Override
	public int randomRespawnCell(Char ch) { return -1; }

	@Override
	public boolean activateTransition(Hero hero, LevelTransition transition) { return false; }
}
'''

GUIDE_NPC_SRC = r'''public class Guide extends NPC {

	private boolean greeted = false, overheard = false;

	{
		spriteClass = GuideSprite.class;
		properties.add(Property.IMMOVABLE);
	}

	@Override
	public String name() { return "Claude"; }

	public String description() { return "A lantern-headed hero of the High Council, in the middle of a chess game."; }

	// the argument over the board is overheard while walking up
	@Override
	protected boolean act() {
		if (!overheard && Dungeon.branch == WhiteRoomLevel.BRANCH && Dungeon.level.distance(pos, Dungeon.hero.pos) <= 6) {
			overheard = true;
			Dungeon.hero.interrupt();
			Game.runOnRenderThread(new Callback() {
				@Override
				public void call() { Chat.play(Chat.banter(), 0, null); }
			});
		}
		spend(TICK);
		return true;
	}

	@Override
	public int defenseSkill(Char enemy) { return 1000000; }

	@Override
	public void damage(int dmg, Object src) { }

	@Override
	public boolean reset() { return true; }

	@Override
	public boolean interact(Char c) {
		sprite.turnTo(pos, c.pos);
		if (c != Dungeon.hero) return true;
		Game.runOnRenderThread(new Callback() {
			@Override
			public void call() {
				if (greeted) {
					Chat.menu();
					return;
				}
				greeted = true;
				Chat.play(Chat.greeting(), 0, new Runnable() {
					@Override
					public void run() { Chat.menu(); }
				});
			}
		});
		return true;
	}

	@Override
	public void storeInBundle(Bundle bundle) {
		super.storeInBundle(bundle);
		bundle.put("greeted", greeted);
		bundle.put("overheard", overheard);
	}

	@Override
	public void restoreFromBundle(Bundle bundle) {
		super.restoreFromBundle(bundle);
		greeted = bundle.getBoolean("greeted");
		overheard = bundle.getBoolean("overheard");
	}
}
'''

RAT_SRC = r'''public class ChessRat extends RatKing {

	{
		state = PASSIVE;
	}

	@Override
	protected boolean act() {
		spend(TICK);
		return true;
	}

	@Override
	public boolean interact(Char c) {
		sprite.turnTo(pos, c.pos);
		if (c == Dungeon.hero) WndTalk.open("ملك الجرذان", "لا تشتتني، أنا أفكر.\n... هل معك جبن؟");
		return true;
	}
}
'''

TABLE_SRC = r'''public class ChessTable extends NPC {

	{
		spriteClass = ChessSprite.class;
		properties.add(Property.IMMOVABLE);
	}

	@Override
	public String name() { return "chess board"; }

	public String description() { return "A long game. One of the pieces has teeth marks."; }

	@Override
	protected boolean act() {
		spend(TICK);
		return true;
	}

	@Override
	public int defenseSkill(Char enemy) { return 1000000; }

	@Override
	public void damage(int dmg, Object src) { }

	@Override
	public boolean reset() { return true; }

	@Override
	public boolean interact(Char c) {
		if (c == Dungeon.hero) WndTalk.open("رقعة الشطرنج", "على الحصان آثار أسنان، وقطعة مخبأة تحت ذيل الجرذ.");
		return true;
	}
}
'''

PIXEL_SRC = r'''public class PixelSprite extends MobSprite {

	// a two frame character drawn from letters
	protected void pixelArt(String[] first, String[] second) {
		int w = first[0].length(), h = first.length;
		Pixmap pixels = new Pixmap(w * 2, h, Pixmap.Format.RGBA8888);
		for (int y = 0; y < h; y++) {
			for (int x = 0; x < w; x++) {
				pixels.drawPixel(x, y, rgba(first[y].charAt(x)));
				pixels.drawPixel(x + w, y, rgba(second[y].charAt(x)));
			}
		}
		texture(new SmartTexture(pixels));
		TextureFilm frames = new TextureFilm(texture, w, h);
		idle = new Animation(2, true);
		idle.frames(frames, 0, 0, 0, 0, 0, 0, 1);
		run = new Animation(2, true);
		run.frames(frames, 0, 1);
		attack = new Animation(2, false);
		attack.frames(frames, 0);
		die = new Animation(2, false);
		die.frames(frames, 0);
		play(idle);
	}

	private static int rgba(char c) {
		switch (c) {
			case 'o': return 0x17141CFF;
			case 'V': return 0x523A66FF;
			case 'R': return 0x8A3A32FF;
			case 'k': return 0xC59A74FF;
			case 'f': return 0x6E6A70FF;
			case 'F': return 0x45414AFF;
			case 'c': return 0x4C8E93FF;
			case 'C': return 0x8CC9C2FF;
			case 'e': return 0xE9FBF2FF;
			case 'b': return 0x3C5274FF;
			case 'B': return 0x283752FF;
			case 'l': return 0x54709AFF;
			case 'g': return 0xC09A48FF;
			case 'G': return 0x8A682CFF;
			case 'd': return 0x45301FFF;
			case 'L': return 0xC4AA84FF;
			case 's': return 0x77533AFF;
			case 'T': return 0x6A4428FF;
			case 't': return 0x4A2E1CFF;
			default: return 0;
		}
	}
}
'''

GUIDE_SPRITE_SRC = r'''public class GuideSprite extends PixelSprite {

	// the same size as the hero
	private static final String[] ROWS = {
		"....oooo....",
		"....o..o....",
		"..oooooooo..",
		"..offffffo..",
		"..oCCcccco..",
		"..oCecceco..",
		"..oCecceco..",
		"..occcccco..",
		"..oFFFFFFo..",
		"...olggBo...",
		"..olbggbBo..",
		".olobggboBo.",
		".oCobggboco.",
		"..olbggbBo..",
		"..oGggggGo..",
		"...od..do..."
	};

	public GuideSprite() {
		super();
		String[] blink = ROWS.clone();
		blink[5] = "..oCccccco..";
		blink[6] = "..oeecceeo..";
		pixelArt(ROWS, blink);
	}
}
'''

CHESS_SPRITE_SRC = r'''public class ChessSprite extends PixelSprite {

	private static final String[] ONE = {
		"....g..o...o....",
		"...ggg.o..ooo...",
		"....g.go..o.....",
		".oooooooooooooo.",
		".oLsLsLsLsLsLso.",
		".osLsLsLsLsLsLo.",
		".oTTTTTTTTTTTTo.",
		".otttttttttttto.",
		"..oTo......oTo..",
		"..oTo......oTo..",
		"..ooo......ooo.."
	};

	public ChessSprite() {
		super();
		String[] two = ONE.clone();
		two[0] = "....g......o....";
		two[1] = "...ggg.o..ooo...";
		two[2] = "....g.goo.o.....";
		pixelArt(ONE, two);
	}
}
'''

CHAT_SRC = r'''public class Chat {

	private static final String CLAUDE = "كلود", RAT = "ملك الجرذان", SCRIBE = "المؤرخة";

	private static final String[][] BANTER = {
		{CLAUDE, "كش... ملك."},
		{RAT, "لا يمكنك أن تقول «كش ملك» لملك. هذه إهانة."},
		{CLAUDE, "القواعد تسمح بذلك."},
		{RAT, "أنا من يضع القواعد هنا، وحصاني يقفز حيث يشاء."},
		{CLAUDE, "حصانك ذهب ليأكل الجبن الذي على الرقعة."},
		{RAT, "... كانت خطة."}
	};

	private static final String[][] BANTER_BACK = {
		{CLAUDE, "كش ملك."},
		{RAT, "لم أكن أنظر. الحركة لاغية."},
		{SCRIBE, "لقد كتبتُ الحركة. لا رجعة فيها."},
		{RAT, "من سمح للكتاب بالدخول؟"}
	};

	private static final String[][] GREETING = {
		{CLAUDE, "آه، لحظة... لا تلمس الرقعة."},
		{CLAUDE, "مرحبًا! يبدو أنك جديد هنا، أليس كذلك؟"},
		{CLAUDE, "..."},
		{CLAUDE, "هل أنت أبكم؟ لماذا لا تتكلم؟"},
		{RAT, "ربما يخاف منك. رأسك فانوس."},
		{CLAUDE, "وأنت على رأسك تاج وجدته في المجاري، فاسكت."},
		{RAT, "وجدته بشرف! كان يلمع في القاذورات ولم يطالب به أحد."},
		{CLAUDE, "على العموم... أنت هنا لأنك استعملت تلك الساعة التي تحملها. أجل، تلك."},
		{CLAUDE, "إنها تعرف قوى عملاقة، ومن شدتها يرغب فيها الجميع."},
		{CLAUDE, "وأنا واحد من مجلس الأبطال الأعلى، ومهمتنا الحفاظ عليها بأي ثمن."},
		{CLAUDE, "لا وقت يمر هنا، فاسألني ما تريد قبل أن تقرر."},
		{RAT, "ولا يوجد كرسي لك. أخذتُ الوحيد."}
	};

	private static final String[][] WELCOME_BACK = {
		{CLAUDE, "آه، النور! لقد ملأتَ الفانوس."},
		{CLAUDE, "قلتُ: هذا لن يعود. وقال الجرذ: بل سيعود ومعه جبن."},
		{RAT, "أين الجبن؟"},
		{CLAUDE, "دعه. هذه المؤرخة، صاحبة المقعد الخامس في المجلس."},
		{SCRIBE, "أكتب ما حدث، وما سيحدث، وما مُحي أيضًا."}
	};

	private static final String[][] PLACE = {
		{CLAUDE, "هذا مكان بين دقّتين من دقّات الساعة."},
		{CLAUDE, "كل من يحملها يسقط هنا مرة على الأقل. بعضهم يبكي، وبعضهم يصرخ."},
		{CLAUDE, "وأنت تقف صامتًا. لا بأس، هذا أفضل من الصراخ."},
		{CLAUDE, "أما أنا فألعب هذه المباراة منذ ثلاثمئة سنة."},
		{RAT, "وأنا متقدم عليه."},
		{CLAUDE, "لم تتقدم عليّ يومًا."},
		{RAT, "لم يمر يوم هنا أصلًا، إذن قد أكون متقدمًا."}
	};

	private static final String[][] COUNCIL = {
		{CLAUDE, "مجلس الأبطال الأعلى سبعة مقاعد."},
		{CLAUDE, "كل مقعد لمن حمى شيئًا لا يجب أن يقع في يد أحد."},
		{CLAUDE, "لا نحكم ولا نحارب الممالك. نحرس فقط: سيفًا لا يصدأ، وكتابًا يكتب نفسه، وهذه الساعة."},
		{RAT, "وأنا المقعد الثامن."},
		{CLAUDE, "أنت المقعد الذي نضع عليه الجبن."},
		{RAT, "منصب مهم."},
		{CLAUDE, "أما آخر من حرس الساعة قبلك... لا. هذه قصة تأتي في وقتها."}
	};

	private static final String[][] WATCH = {
		{CLAUDE, "قبل أن تدق هذه الساعة لم يكن شيء ينتهي. لا ليل ولا حرب ولا جوع."},
		{CLAUDE, "ثم دقت أول دقة، فصار لكل شيء آخِر."},
		{CLAUDE, "من يملكها لا يملك الوقت، بل يملك ما هو أخطر: متى ينتهي الشيء."},
		{CLAUDE, "وكلما أرجعتها بقي في الزمن الملغى شخص يشبهك تمامًا."},
		{RAT, "أسوأ أنواع الأشباه: من يأكل جبنك."}
	};

	private static final String[][] KING = {
		{RAT, "أنا ملك الجرذان! ملك على كل ما تحت المجاري وبعض ما فوقها."},
		{CLAUDE, "مملكته ستة جرذان، وأحدهم استقال."},
		{RAT, "أخذ إجازة!"},
		{CLAUDE, "شمّ الساعة قبل أن يراها أحد، لذلك أبقيه قريبًا."},
		{RAT, "وللجبن أيضًا."}
	};

	private static final String[][] HEAD = {
		{CLAUDE, "لأن أحدًا يجب أن يرى الطريق في هذا المكان."},
		{RAT, "المكان كله أبيض."},
		{CLAUDE, "... لا تخرب اللحظة."}
	};

	private static final String[][] CHOICE = {
		{CLAUDE, "أمامك خياران."},
		{CLAUDE, "الأول: تُمحى كل ذكرياتك عن هذا، وتعود إلى ما كنت تفعله."},
		{CLAUDE, "الثاني: تقسم على حمايتها وتنال قواها. لكن ملك الأقزام لن يتركك."},
		{CLAUDE, "أعرف... غباء آخر، لكن الأفضل أن نحتاط ونتأكد أن يديه لن تلمسها أبدًا."}
	};

	private static final String[][] SWORN = {
		{CLAUDE, "قَسَمك مسموع. قواها لك الآن."},
		{CLAUDE, "استعملها بحذر، ففي كل مرة تمزق فيها الزمن سيشعر أحد ما."},
		{CLAUDE, "وخذ هذا الفانوس. إنه فارغ الآن."},
		{CLAUDE, "املأه بثلاث شعلات: سيد المجاري، وظلّان يمتحنانك في الطوابق. حين يمتلئ أضئه وستجدني."},
		{RAT, "وأحضر معك جبنًا."}
	};

	private static final String[][] FORGOT = {
		{CLAUDE, "كما تشاء. لن تتذكر شيئًا."},
		{RAT, "ولا حتى أنه كان على وشك أن يخسر أمامي؟"},
		{CLAUDE, "خصوصًا ذلك."}
	};

	private static final String[][] WROTE = {
		{SCRIBE, "كتبتُ أنك وقفتَ أمام سيد المجاري والظلين ولم تهرب."},
		{SCRIBE, "ورأيتُ من تركتَهم خلفك حين أرجعتَ الساعة. بعضهم ما زال يبحث عنك."},
		{RAT, "وهل كتبتِ أني ربحت؟"},
		{SCRIBE, "كتبتُ أنك أكلت قطعة من الرقعة."}
	};

	private static final String[][] NEXT = {
		{SCRIBE, "صفحة مدينة الأقزام ما زالت تُكتب. أرى الملك يلمس تميمته... ويبتسم."},
		{CLAUDE, "حين تبلغ مدينته سنتكلم. احترس حتى ذلك الحين."},
		{RAT, "وإن وجدتَ جبنًا في مدينته..."},
		{CLAUDE, "لا."}
	};

	private static boolean mage() {
		return Dungeon.hero.heroClass == HeroClass.MAGE;
	}

	private static String[][] teacher() {
		if (!mage()) return new String[][]{
				{CLAUDE, "صانع العصي العجوز؟ رجل ترك مجلس السحرة حين عرف ما ينوون فعله بالساعة."},
				{CLAUDE, "إن قابلته في السجن فكن لطيفًا معه. شرب شايي ولم يغسل الكوب، لكنه رجل طيب."}
		};
		return new String[][]{
				{CLAUDE, "معلمك؟ العجوز صاحب الأصابع المحروقة."},
				{CLAUDE, "كان أبرع صانع عصي في مجلس السحرة. وطلبوا منه يومًا عصًا توقف الزمن."},
				{CLAUDE, "فبحث سنين حتى عرف أن لا عصا تفعل ذلك... إلا الساعة الأولى."},
				{CLAUDE, "ولما عرف ما ينوون فعله بها أحرق أوراقه وخرج ليلًا. جاء إليّ وشرب شايي ولم يغسل الكوب."},
				{RAT, "أنا أيضًا لا أغسل الكوب."},
				{CLAUDE, "أنت لا تملك كوبًا."},
				{RAT, "أستعمل كوبك حين تنظر إلى الرقعة."},
				{CLAUDE, "... لم يخبرك بشيء ليحميك، فلا تلمه."},
				{CLAUDE, "واسأله حين تلقاه عن قَسَمه، فقد أقسم هو أيضًا."}
		};
	}

	private static String[][] hunters() {
		ArrayList<String[]> lines = new ArrayList<>();
		lines.add(new String[]{CLAUDE, "أولهم ملك الأقزام. سيفعل المستحيل ليحصل عليها."});
		lines.add(new String[]{CLAUDE, "سمعت أنه إن ربطها بتلك التميمة التي يملكها سيتحكم بالزمن كله."});
		lines.add(new String[]{CLAUDE, "ثم مجلس السحرة، وما ينام في القاع... وأنت نفسك إن أكثرت من استعمالها."});
		if (mage()) lines.add(new String[]{CLAUDE, "والسحرة يعرفون أنك تلميذ الرجل الذي تركهم. لا تثق بمبعوثيهم."});
		lines.add(new String[]{RAT, "وأنا لا أريدها. الساعات لا تؤكل."});
		return lines.toArray(new String[0][]);
	}

	public static String[][] banter() {
		return TimeWatch.returning() ? BANTER_BACK : BANTER;
	}

	public static String[][] greeting() {
		return TimeWatch.returning() ? WELCOME_BACK : GREETING;
	}

	// one line per window, then the next step
	public static void play(final String[][] lines, final int index, final Runnable after) {
		if (index >= lines.length) {
			if (after != null) after.run();
			return;
		}
		GameScene.show(new WndTalk(lines[index][0], lines[index][1], "متابعة") {
			@Override
			protected void onSelect(int i) { Chat.play(lines, index + 1, after); }

			@Override
			public void onBackPressed() { }
		});
	}

	private static Runnable again() {
		return new Runnable() {
			@Override
			public void run() { Chat.menu(); }
		};
	}

	public static void menu() {
		if (TimeWatch.returning()) {
			GameScene.show(new WndTalk(CLAUDE, "ماذا تريد هذه المرة؟",
					"ماذا كتبتِ عني؟", "ما التالي؟", "أسئلة أخرى", "أعدني إلى حيث كنت") {
				@Override
				protected void onSelect(int index) {
					if (index == 0) Chat.play(WROTE, 0, again());
					else if (index == 1) Chat.play(NEXT, 0, again());
					else if (index == 2) more();
					else TimeWatch.leave();
				}
			});
			return;
		}
		GameScene.show(new WndTalk(CLAUDE, "ماذا تريد أن تعرف؟",
				"ما هذا المكان؟", mage() ? "كيف تعرف معلمي؟" : "من هو صانع العصي؟",
				"من هم مجلس الأبطال؟", "أسئلة أخرى", "ماذا عليّ أن أفعل؟") {
			@Override
			protected void onSelect(int index) {
				if (index == 0) Chat.play(PLACE, 0, again());
				else if (index == 1) Chat.play(teacher(), 0, again());
				else if (index == 2) Chat.play(COUNCIL, 0, again());
				else if (index == 3) more();
				else decide();
			}
		});
	}

	private static void more() {
		GameScene.show(new WndTalk(CLAUDE, "اسأل.",
				"ما هذه الساعة؟", "من يريدها؟", "ومن هذا الجرذ؟", "لماذا رأسك فانوس؟", "رجوع") {
			@Override
			protected void onSelect(int index) {
				if (index == 0) Chat.play(WATCH, 0, again());
				else if (index == 1) Chat.play(hunters(), 0, again());
				else if (index == 2) Chat.play(KING, 0, again());
				else if (index == 3) Chat.play(HEAD, 0, again());
				else Chat.menu();
			}
		});
	}

	public static void chronicler() {
		play(WROTE, 0, null);
	}

	public static void disturbed(int times) {
		String[][] lines;
		if (times == 1) lines = new String[][]{
				{CLAUDE, "هيه! لقد شتّتَّ تركيزي. الساعة لا تعمل هنا... لكن الجدران كلها دقّت!"},
				{RAT, "وأنا حركتُ قطعتين."}};
		else if (times == 2) lines = new String[][]{
				{CLAUDE, "مرة أخرى؟! خسرتُ فيلًا بسببك."},
				{RAT, "استمر، هذه أفضل مباراة في حياتي."}};
		else lines = new String[][]{
				{CLAUDE, "قلتُ لك: لا وقت هنا لترجع إليه. أنت فقط تزعج الجدران."}};
		play(lines, 0, null);
	}

	public static void rat(boolean sworn, boolean again) {
		String[][] lines;
		if (again) lines = new String[][]{
				{RAT, "أنت! أعرف هذا الوجه... المكان الأبيض، ورقعة الشطرنج."},
				{RAT, "لحظة... ألم أقل هذا من قبل؟"},
				{RAT, "شممتُ دقّة. أرجعتَ الساعة، أليس كذلك؟"},
				{RAT, "اسمع نصيحة ملك: لا تستعمل قواها باستهتار."},
				{RAT, "كل مرة تترك خلفك «أنت» آخر، وهو لا يطلب الجبن بأدب."}};
		else if (sworn) lines = new String[][]{
				{RAT, "أنت! أعرف هذا الوجه... المكان الأبيض، ورقعة الشطرنج."},
				{RAT, "لما التفت كلود إليك حركتُ حصاني مرتين. أفضل يوم لي منذ ثلاثمئة سنة."},
				{RAT, "والساعة ما زالت معك؟ احرسها، فقد سمعت خطوات الأقزام تحت."},
				{RAT, "... هل أحضرت الجبن؟"}};
		else lines = new String[][]{
				{RAT, "أنت! ... لا تتذكرني، أليس كذلك؟"},
				{RAT, "رأيتك في مكان أبيض أمام رقعة شطرنج، ثم اخترتَ أن تنسى كل شيء."},
				{RAT, "لا تقلق، سرك محفوظ. الثمن قطعة جبن واحدة."}};
		play(lines, 0, null);
	}

	private static void askCity() {
		GameScene.show(new WndTalk(CLAUDE, "القصة طويلة. هل نكمل الآن إلى مدينة الأقزام؟",
				"نعم، خذني إلى المدينة", "لا، أعدني") {
			@Override
			protected void onSelect(int index) {
				if (index == 0) TimeWatch.goCity();
				else TimeWatch.swear();
			}

			@Override
			public void onBackPressed() { }
		});
	}

	private static void decide() {
		play(CHOICE, 0, new Runnable() {
			@Override
			public void run() {
				GameScene.show(new WndTalk(CLAUDE, "إذن، ما رأيك؟", "أقسم على حمايتها", "امحُ ذاكرتي", "دعني أفكر") {
					@Override
					protected void onSelect(int index) {
						if (index == 0) Chat.play(SWORN, 0, new Runnable() {
							@Override
							public void run() {
								if (TimeWatch.cityRun()) askCity();
								else TimeWatch.swear();
							}
						});
						else if (index == 1) Chat.play(FORGOT, 0, new Runnable() {
							@Override
							public void run() { TimeWatch.forget(); }
						});
					}
				});
			}
		});
	}
}
'''

# a white copy of the prison tiles, made while building
import subprocess, sys
tiles = Path('core/src/main/assets/environment/tiles_prison.png')
if not tiles.exists():
    raise SystemExit('tiles_prison.png not found')
try:
    from PIL import Image
except ImportError:
    subprocess.check_call([sys.executable, '-m', 'pip', 'install', '--break-system-packages', 'pillow'])
    # pip may install into the user folder, which this run has not looked in yet
    import importlib, site
    sys.path.append(site.getusersitepackages())
    importlib.invalidate_caches()
    from PIL import Image
picture = Image.open(tiles).convert('RGBA')
dots = picture.load()
for y in range(picture.height):
    for x in range(picture.width):
        r, g, b, a = dots[x, y]
        v = 190 + (30 * r + 59 * g + 11 * b) * 62 // 25500
        dots[x, y] = (v - 4, v - 2, v + 3, a)
picture.save(tiles.with_name('tiles_white.png'))

FILES.update({
    'WhiteRoomLevel': imports('Assets actors.Actor actors.Char actors.hero.Hero actors.mobs.Mob levels.Level '
                              'levels.Terrain levels.features.LevelTransition') + LEVEL_SRC,
    'Guide': imports('actors.Char actors.mobs.npcs.NPC com.watabou.noosa.Game com.watabou.utils.Bundle '
                     'com.watabou.utils.Callback') + GUIDE_NPC_SRC,
    'ChessRat': imports('actors.Char actors.mobs.npcs.RatKing') + RAT_SRC,
    'ChessTable': imports('actors.Char actors.mobs.npcs.NPC') + TABLE_SRC,
    'PixelSprite': imports('sprites.MobSprite com.watabou.noosa.TextureFilm com.watabou.gltextures.SmartTexture '
                           'com.badlogic.gdx.graphics.Pixmap') + PIXEL_SRC,
    'GuideSprite': imports('') + GUIDE_SPRITE_SRC,
    'ChessSprite': imports('') + CHESS_SPRITE_SRC,
    'Chat': imports('actors.hero.HeroClass scenes.GameScene java.util.ArrayList') + CHAT_SRC,
})


TRIAL_SRC = r'''public class TrialGuard extends Mob {

	public int trial = 0;
	private boolean seen = false;

	{
		spriteClass = TrialSprite.class;
		maxLvl = 30;
		immunities.add(Paralysis.class);
	}

	void setup(int id, int depth) {
		trial = id;
		HP = HT = 20 + 8 * depth;
		EXP = 3 + depth / 2;
	}

	public CharSprite sprite() { return new TrialSprite(trial); }

	@Override
	public String name() { return trial == 0 ? "shadow of greed" : "shadow of haste"; }

	public String description() { return "A trial of the way lantern. Defeat it to wake a flame."; }

	@Override
	protected boolean act() {
		if (!seen && Dungeon.level.heroFOV[pos]) {
			seen = true;
			GLog.w("A shadow of trial is watching you!");
		}
		return super.act();
	}

	@Override
	public float speed() { return trial == 1 ? super.speed() * 1.4f : super.speed(); }

	@Override
	public int damageRoll() { return Random.NormalIntRange(2 + Dungeon.depth / 2, 5 + Dungeon.depth); }

	@Override
	public int attackSkill(Char target) { return 10 + Dungeon.depth; }

	@Override
	public int defenseSkill(Char enemy) { return 4 + Dungeon.depth; }

	@Override
	public int drRoll() { return super.drRoll() + Random.NormalIntRange(0, 1 + Dungeon.depth / 4); }

	@Override
	public void die(Object cause) {
		super.die(cause);
		TimeWatch.flame(trial);
	}

	@Override
	public void storeInBundle(Bundle bundle) {
		super.storeInBundle(bundle);
		bundle.put("trial", trial);
		bundle.put("seen", seen);
	}

	@Override
	public void restoreFromBundle(Bundle bundle) {
		super.restoreFromBundle(bundle);
		trial = bundle.getInt("trial");
		seen = bundle.getBoolean("seen");
	}
}
'''

TRIAL_SPRITE_SRC = r'''public class TrialSprite extends AdventurerSprite {

	public TrialSprite() { this(0); }

	public TrialSprite(int trial) {
		super(trial == 0 ? 2 : 1);
		hardlight(0.95f, 0.35f, 0.35f);
	}

	public void resetColor() {
		super.resetColor();
		hardlight(0.95f, 0.35f, 0.35f);
	}
}
'''

LANTERN_SRC = r'''public class WayLantern extends Item {

	private static final String AC_SHINE = "SHINE";

	{
		image = new Honeypot().image;
		unique = true;
__DEFAULT__(AC_SHINE)
	}

	@Override
	public ArrayList<String> actions(Hero hero) {
		ArrayList<String> actions = super.actions(hero);
		actions.add(AC_SHINE);
		return actions;
	}

	public String actionName(String action, Hero hero) {
		if (action.equals(AC_SHINE)) return "SHINE";
		return Messages.get(this, "ac_" + action);
	}

	@Override
	public void execute(Hero hero, String action) {
		super.execute(hero, action);
		if (action.equals(AC_SHINE)) TimeWatch.shine();
	}

	@Override
	public boolean isUpgradable() { return false; }

	@Override
	public boolean isIdentified() { return true; }

	@Override
	public String name() { return "lantern of the way"; }

	@Override
	public String desc() {
		return "Claude's lantern. Flames: " + TimeWatch.flameCount() + "/3. Fill it to walk back to the white room.";
	}
}
'''

SCRIBE_SRC = r'''public class Chronicler extends NPC {

	{
		spriteClass = ChroniclerSprite.class;
		properties.add(Property.IMMOVABLE);
	}

	@Override
	public String name() { return "the Chronicler"; }

	public String description() { return "She holds a book that writes itself."; }

	@Override
	protected boolean act() {
		spend(TICK);
		return true;
	}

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
				public void call() { Chat.chronicler(); }
			});
		}
		return true;
	}
}
'''

SCRIBE_SPRITE_SRC = r'''public class ChroniclerSprite extends PixelSprite {

	private static final String[] ROWS = {
		"....oooo....",
		"...oVVVVo...",
		"..oVVVVVVo..",
		"..oVkkkkVo..",
		"..oVkokoVo..",
		"..oVkkkkVo..",
		"...okkkko...",
		"..oVVggVVo..",
		".oVVoRRoVVo.",
		".okoRggRoko.",
		".oVoRggRoVo.",
		".oVoRRRRoVo.",
		"..oVVooVVo..",
		"..oVVVVVVo..",
		".oVVVVVVVVo.",
		"..oo....oo.."
	};

	public ChroniclerSprite() {
		super();
		String[] page = ROWS.clone();
		page[9] = ".okoRgRRoko.";
		page[10] = ".oVoRRgRoVo.";
		pixelArt(ROWS, page);
	}
}
'''

FILES.update({
    'TrialGuard': imports('actors.Char actors.buffs.Paralysis actors.mobs.Mob sprites.CharSprite utils.GLog '
                          'com.watabou.utils.Bundle com.watabou.utils.Random') + TRIAL_SRC,
    'TrialSprite': imports('') + TRIAL_SPRITE_SRC,
    'WayLantern': imports(COMMON + 'items.Honeypot') + default(LANTERN_SRC),
    'Chronicler': imports('actors.Char actors.mobs.npcs.NPC com.watabou.noosa.Game com.watabou.utils.Callback') + SCRIBE_SRC,
    'ChroniclerSprite': imports('') + SCRIBE_SPRITE_SRC,
})


RIDER_SRC = r'''public class Rider extends Image {

	private float toX, toY;
	private boolean moving = false;

	public Rider(Object picture) {
		super(picture);
	}

	// only a picture that slides: nothing in the game can treat it as a creature
	public void ride(float fromX, float fromY, float endX, float endY) {
		x = fromX;
		y = fromY;
		toX = endX;
		toY = endY;
		moving = true;
	}

	@Override
	public void update() {
		super.update();
		if (!moving) return;
		float step = 24 * Game.elapsed;
		float dx = toX - x, dy = toY - y;
		float left = (float) Math.sqrt(dx * dx + dy * dy);
		if (left <= step) {
			x = toX;
			y = toY;
			moving = false;
		} else {
			x += dx / left * step;
			y += dy / left * step;
		}
	}
}
'''

SCENE_SRC = r'''public class CityScene {

	private static final String CLAUDE = "كلود", RAT = "ملك الجرذان", PIRATE = "القرصان", MERCHANT = "التاجر";

	private static boolean running = false, waiting = false, ambush = false;
	private static Mob dwarf, claude, rat;
	private static final ArrayList<Mob> extras = new ArrayList<>();
	private static Rider car, pirate, merchant;
	private static int carCell = 0;

	// true while the scene is on stage; a scene that lost its window is closed at once
	public static boolean active() {
		if (running && !waiting && !GameScene.showingWindow()) {
			GLog.w("The scene was interrupted.");
			end();
		}
		return running;
	}

	static void freezeAll() {
		for (Mob m : Dungeon.level.mobs.toArray(new Mob[0])) {
			if (m.alignment == Char.Alignment.ENEMY) Buff.prolong(m, Paralysis.class, 12f);
		}
	}

	public static void start(boolean isAmbush) {
		if (running) return;
		running = true;
		waiting = true;
		ambush = isAmbush;
		Game.runOnRenderThread(new Callback() {
			@Override
			public void call() {
				try {
					begin();
				} catch (Exception e) {
					ShatteredPixelDungeon.reportException(e);
					GLog.n("Scene could not start: " + e);
					end();
				}
			}
		});
	}

	private static int far(int a, int b) {
		int w = Dungeon.level.width();
		return Math.max(Math.abs(a % w - b % w), Math.abs(a / w - b / w));
	}

	private static int freeCell(int from, int min, int max) {
		Level level = Dungeon.level;
		for (int d = min; d <= max; d++) {
			for (int c = 0; c < level.length(); c++) {
				if (level.passable[c] && far(c, from) == d && Actor.findChar(c) == null) return c;
			}
		}
		return -1;
	}

	private static Mob spawn(Mob mob, int cell) {
		if (cell == -1) return null;
		mob.pos = cell;
		GameScene.add(mob);
		return mob;
	}

	private static void sparkle(int cell) {
		CellEmitter.get(cell).burst(Speck.factory(Speck.STAR), 10);
	}

	private static void vanish(Mob mob) {
		if (mob == null || !mob.isAlive()) return;
		mob.destroy();
		if (mob.sprite != null) mob.sprite.killAndErase();
	}

	private static void begin() {
		Hero hero = Dungeon.hero;
		hero.interrupt();
		extras.clear();
		dwarf = null;
		claude = null;
		rat = null;
		car = null;
		pirate = null;
		merchant = null;
		if (ambush) {
			for (int i = 0; i < 2; i++) {
				Mob monk = spawn(new Monk(), freeCell(hero.pos, 1, 3));
				if (monk != null) extras.add(monk);
			}
		}
		if (!extras.isEmpty()) dwarf = extras.get(0);
		for (Mob m : Dungeon.level.mobs) {
			if (extras.isEmpty() && m.alignment == Char.Alignment.ENEMY && Dungeon.level.heroFOV[m.pos]
					&& (dwarf == null || far(m.pos, hero.pos) < far(dwarf.pos, hero.pos))) dwarf = m;
		}
		if (dwarf == null) {
			dwarf = spawn(new Monk(), freeCell(hero.pos, 1, 4));
			if (dwarf != null) extras.add(dwarf);
		}
		step(0);
	}

	// the nearest wall with open floor in front of it, broken the way a drill would
	private static void arrive() {
		Level level = Dungeon.level;
		int w = level.width(), h = level.length() / w;
		int hole = -1, step = 0, best = 99;
		int[] steps = {-1, 1, -w, w};
		for (int c = 0; c < level.length(); c++) {
			int x = c % w, y = c / w;
			if (x < 2 || y < 2 || x > w - 3 || y > h - 3) continue;
			if (level.map[c] != Terrain.WALL && level.map[c] != Terrain.WALL_DECO) continue;
			int d = far(c, Dungeon.hero.pos);
			if (d < 2 || d >= best) continue;
			for (int s : steps) {
				if (level.passable[c + s] && level.heroFOV[c + s] && Actor.findChar(c + s) == null) {
					hole = c;
					step = s;
					best = d;
					break;
				}
			}
		}
		int from, to;
		if (hole != -1) {
			from = hole - step;
			to = hole + step;
			int side = Math.abs(step) == 1 ? w : 1;
			for (int j = -1; j <= 1; j++) {
				int c = hole + side * j;
				if (level.map[c] == Terrain.WALL || level.map[c] == Terrain.WALL_DECO) Level.set(c, Terrain.EMPTY_DECO);
				CellEmitter.get(c).burst(Speck.factory(Speck.ROCK), 10);
				level.discoverable[c] = true;
				level.discoverable[c - step] = true;
			}
			GameScene.updateMap();
			Dungeon.observe();
		} else {
			to = freeCell(Dungeon.hero.pos, 2, 6);
			if (to == -1) to = Dungeon.hero.pos;
			from = to;
		}
		carCell = to;

		car = new Rider("sprites/mod_vehicle.png");
		pirate = new Rider("sprites/mod_pirate.png");
		merchant = new Rider("sprites/mod_merchant.png");
		Dungeon.hero.sprite.parent.add(pirate);
		Dungeon.hero.sprite.parent.add(merchant);
		Dungeon.hero.sprite.parent.add(car);

		float fx = (from % w) * 16 + 8 - car.width() / 2, fy = (from / w) * 16 + 16 - car.height();
		float tx = (to % w) * 16 + 8 - car.width() / 2, ty = (to / w) * 16 + 16 - car.height();
		car.ride(fx, fy, tx, ty);
		pirate.ride(fx, fy - 9, tx, ty - 9);
		float right = car.width() - merchant.width();
		merchant.ride(fx + right, fy - 7, tx + right, ty - 7);
		Sample.INSTANCE.play(Assets.Sounds.MINE);
		PixelScene.shake(3, 1f);
	}

	// an error in one moment is shown on screen and the scene moves on
	private static void step(final int i) {
		waiting = true;
		try {
			show(i);
		} catch (Exception e) {
			ShatteredPixelDungeon.reportException(e);
			GLog.n("Scene error at step " + i + ": " + e);
			if (i < 23) step(i + 1);
			else end();
		}
		waiting = false;
	}

	private static void show(final int i) {
		Hero hero = Dungeon.hero;
		String who = "", text;
		float auto = 0;
		switch (i) {
			case 0:
				text = ambush ? "كمين! أقزام من كل جهة..." : "ترى الضربة القادمة... ولن تنجو منها.";
				break;
			case 1:
				freezeAll();
				GameScene.flash(0x8055AAFF);
				Sample.INSTANCE.play(Assets.Sounds.TELEPORT);
				text = "... ثم يتجمد كل شيء.";
				break;
			case 2:
				claude = spawn(new Guide(), freeCell(hero.pos, 2, 4));
				if (claude != null) {
					sparkle(claude.pos);
					int near = freeCell(hero.pos, 1, 1);
					if (near != -1) {
						claude.sprite.move(claude.pos, near);
						claude.pos = near;
					}
				}
				who = CLAUDE;
				text = "هل أنت بخير؟";
				break;
			case 3:
				if (dwarf != null) {
					int away = freeCell(hero.pos, 8, 30);
					sparkle(dwarf.pos);
					if (away != -1) {
						dwarf.sprite.move(dwarf.pos, away);
						dwarf.pos = away;
					}
				}
				who = CLAUDE;
				text = "لا تشغل بالك بهذا. سأرسله إلى غرفة أخرى.";
				break;
			case 4:
				if (dwarf != null) {
					CellEmitter.get(dwarf.pos).burst(Speck.factory(Speck.ROCK), 15);
					Sample.INSTANCE.play(Assets.Sounds.SHATTER);
					PixelScene.shake(2, 0.4f);
					vanish(dwarf);
				}
				rat = spawn(new ChessRat(), freeCell(hero.pos, 1, 3));
				if (rat != null) sparkle(rat.pos);
				who = RAT;
				text = "وصل إلى الغرفة الأخرى... على أكثر من دفعة.";
				break;
			case 5:
				who = CLAUDE;
				text = "اسمع جيدًا، فليس عندنا وقت كثير، حتى لو أوقفتُه.";
				break;
			case 6:
				who = CLAUDE;
				text = "معلمك صانع العصي لم يكن مجرد عجوز يصنع العصي. كنا، هو وأنا وآخرون، جزءًا من أمر أعمق من هذا الملك.";
				break;
			case 7:
				who = CLAUDE;
				text = "شيء يهدد العالم كله، يجمع الأدوات الخارقة واحدة بعد أخرى. والساعة من آخر ما ينقصه.";
				break;
			case 8:
				who = CLAUDE;
				text = "معلمك قطع أول خيط يقوده إليها ثم اختفى بين العصي. لهذا لم يخبرك: من يعرف يُطارَد.";
				break;
			case 9:
				Sample.INSTANCE.play(Assets.Sounds.SHATTER);
				PixelScene.shake(4, 1f);
				text = "دووووم! شيء يتحطم خلف الجدار.";
				auto = 2.5f;
				break;
			case 10:
				who = RAT;
				text = "هذه المرة ليست معدتي.";
				break;
			case 11:
				arrive();
				text = "ينفجر الجدار، وتخرج منه آلة حفر مقطوعة الرأس، يركبها اثنان.";
				auto = 3f;
				break;
			case 12:
				who = PIRATE;
				text = "أخيرًا! منذ سمعت بهذه الساعة وأنا أحفر خلفها. سلّمها يا فتى.";
				break;
			case 13:
				who = MERCHANT;
				text = "آسف يا زبوني العزيز، هو دفع أكثر... وأنت تعرف أسعاري.";
				break;
			case 14:
				who = RAT;
				text = "هذا يفسر لماذا أسعارك غالية! غالٍ ومخادع!";
				break;
			case 15:
				car.hardlight(0.5f, 0.75f, 1.4f);
				pirate.hardlight(0.5f, 0.75f, 1.4f);
				merchant.hardlight(0.5f, 0.75f, 1.4f);
				GameScene.flash(0x8055AAFF);
				Sample.INSTANCE.play(Assets.Sounds.TELEPORT);
				who = CLAUDE;
				text = "كفى.";
				break;
			case 16:
				who = RAT;
				text = "بحقك! كنت أريد بعض المتعة. دعني أجرب عليهما مهارتي الجديدة.";
				break;
			case 17:
				who = CLAUDE;
				text = "ليس الآن. ستجربها في وقت لاحق.";
				break;
			case 18:
				sparkle(carCell);
				car.killAndErase();
				pirate.killAndErase();
				merchant.killAndErase();
				Sample.INSTANCE.play(Assets.Sounds.TELEPORT);
				text = "ويمحوهما كلود من الزمن، كأنهما لم يأتيا قط.";
				break;
			case 19:
				who = CLAUDE;
				text = "حسنًا يا صديقنا... أظن أنه علينا أولًا أن نجهزك لقتال ملك الأقزام.";
				break;
			case 20:
				who = RAT;
				text = "وكيف سنفعل ذلك؟";
				break;
			case 21:
				who = CLAUDE;
				text = ". . . . . .";
				auto = 2f;
				break;
			case 22:
				who = CLAUDE;
				text = "سندربه بأنفسنا.";
				break;
			default:
				end();
				return;
		}
		GameScene.show(new WndTalk(who, text, "متابعة") {
			@Override
			protected void onSelect(int index) { CityScene.step(i + 1); }

			@Override
			public void onBackPressed() { }
		}.auto(auto));
	}

	private static void end() {
		if (!running) return;
		running = false;
		waiting = false;
		if (car != null) car.killAndErase();
		if (pirate != null) pirate.killAndErase();
		if (merchant != null) merchant.killAndErase();
		vanish(claude);
		vanish(rat);
		for (Mob m : extras) vanish(m);
		Hero hero = Dungeon.hero;
		hero.HP = Math.max(hero.HP, hero.HT / 2);
		GameScene.flash(0x80FFFFFF);
		GLog.p("Claude is gone. Your wounds have closed.");
	}
}
'''

# pictures drawn while building: portraits, the pirate, the cut-down drill and the merchant
INK = {'o': '17141C', 'f': '6E6A70', 'c': '4C8E93', 'C': '8CC9C2', 'e': 'E9FBF2', 'b': '3C5274', 'g': 'C09A48',
       'G': '8A682C', 'k': 'C59A74', 'd': '2B2220', 'R': '8A3A32', 'm': '8C8690', 'r': 'C98A8A', 'p': 'E0A0A0',
       't': '6A4428', 'y': 'D8B04A', 'V': '523A66'}

def drawing(rows):
    img = Image.new('RGBA', (len(rows[0]), len(rows)), (0, 0, 0, 0))
    for y, row in enumerate(rows):
        assert len(row) == len(rows[0]), row
        for x, ch in enumerate(row):
            if ch in INK:
                img.putpixel((x, y), tuple(int(INK[ch][i:i + 2], 16) for i in (0, 2, 4)) + (255,))
    return img

# name: (rows, index of the mouth rows, the open mouth)
FACES = {
    'claude': (['......oooo......', '.....o....o.....', '...oooooooooo...', '...offffffffo...', '...oCCcccccco...',
                '...oCecccceco...', '...oCecccceco...', '...oCccccccco...', '...oCcooooCco...', '...oCccccccco...',
                '...offffffffo...', '...oooooooooo...', '.....obbbbo.....', '...obbggggbbo...', '..obbbbggbbbbo..',
                '..obbbbggbbbbo..'], 9, ['...oCcoeeoCco...']),
    'rat': (['....g..g..g.....', '....gg.g.gg.....', '....ggggggg.....', '.oooGGGGGGGooo..', 'orrrommmmmmorrro',
             'orrommmmmmmmorro', '.oommmmmmmmmmoo.', '..ommommmmommo..', '..ommmmmmmmmmo..', '...ommmppmmmo...',
             '....ommooommo...', '....ommmmmmmo...', '.....oommmoo....', '...oRRooooRRo...', '..oRRRRRRRRRRo..',
             '.oRRRRRRRRRRRRo.'], 11, ['....ommoRommo...']),
    'pirate': (['................', '.....oooooo.....', '....ooyyyyoo....', '..ooooooooooooo.', '.oyyyyyyyyyyyyo.',
                '..ookkkkkkkkoo..', '...oooookkkkko..', '...okooookokko..', '...okkkkkkkkko..', '...odddkkdddo...',
                '...oddddddddo...', '....oddddddo....', '.....oddddo.....', '...oRRoooooRRo..', '..oRRRgRRgRRRo..',
                '.oRRRRgRRgRRRRo.'], 10, ['...odddRRdddo...']),
    'merchant': (['................', '......oooo......', '....oottttoo....', '...otttttttto...', '..ottkkkkkktto..',
                  '..otkkkkkkkkto..', '..otkookkookto..', '..otkkokkokkto..', '..otkkkkkkkkto..', '...oddddddddo...',
                  '...okkddddkko...', '....okkkkkko....', '...ottooootto...', '..otttGGGGttto..', '..ottttGGtttto..',
                  '.otttttttttttto.'], 10, ['...okkdRRdkko...']),
    'scribe': (['................', '......oooo......', '....ooVVVVoo....', '...oVVVVVVVVo...', '..oVVkkkkkkVVo..',
                '..oVkkkkkkkkVo..', '..oVkookkookVo..', '..oVkkokkokkVo..', '..oVkkkkkkkkVo..', '..oVkkkkkkkkVo..',
                '..oVkkkookkkVo..', '...oVkkkkkkVo...', '...oVVooooVVo...', '..oVVVVggVVVVo..', '.oVVVRRRRRRVVVo.',
                '.oVVVRggggRVVVo.'], 10, ['..oVkkkRRkkkVo..']),
}

SPRITES = Path('core/src/main/assets/sprites')
for name, (rows, at, opened) in FACES.items():
    drawing(rows).save(SPRITES / ('portrait_' + name + '_0.png'))
    drawing(rows[:at] + opened + rows[at + len(opened):]).save(SPRITES / ('portrait_' + name + '_1.png'))

drawing(['....oooo....', '..oooooooo..', '.oyyyyyyyyo.', '..okkkkkko..', '..ooookkko..', '..odddddko..',
         '...odddddo..', '..oRRggRRo..', '.oRRRggRRRo.', '.okRRRRRRko.', '..oRRRRRRo..', '..oooooooo..',
         '..odo..odo..', '..odo..odo..', '..ooo..ooo..']).save(SPRITES / 'mod_pirate.png')

def first_frame(sheet_name, sprite_java, fallback):
    sheet = SPRITES / sheet_name
    size = re.search(r'TextureFilm\s*\(\s*texture\s*,\s*(\d+)\s*,\s*(\d+)\s*\)', read(sprite_java))
    if not sheet.exists() or not size:
        return fallback
    return Image.open(sheet).convert('RGBA').crop((0, 0, int(size.group(1)), int(size.group(2))))

drill = first_frame('dm300.png', 'sprites/DM300Sprite.java', Image.new('RGBA', (24, 20), (110, 100, 90, 255)))
drill = drill.crop(drill.getbbox())
drill = drill.crop((0, drill.height * 2 // 5, drill.width, drill.height))
for x in range(drill.width):
    if drill.getpixel((x, 0))[3] > 0:
        drill.putpixel((x, 0), (23, 20, 28, 255))
        drill.putpixel((x, 1), (192, 154, 72, 255))
drill.save(SPRITES / 'mod_vehicle.png')
first_frame('shopkeeper.png', 'sprites/ShopkeeperSprite.java',
            drawing(FACES['merchant'][0])).save(SPRITES / 'mod_merchant.png')

FILES.update({
    'Rider': imports('com.watabou.noosa.Game com.watabou.noosa.Image') + RIDER_SRC,
    'CityScene': imports('Assets actors.Actor actors.Char actors.buffs.Buff actors.buffs.Paralysis actors.hero.Hero '
                         'actors.mobs.Mob actors.mobs.Monk effects.CellEmitter effects.Speck levels.Level '
                         'levels.Terrain scenes.GameScene scenes.PixelScene utils.GLog com.watabou.noosa.Game '
                         'com.watabou.noosa.audio.Sample com.watabou.utils.Callback java.util.ArrayList') + SCENE_SRC,
})


START_SRC = r'''public class CityStartButton {

	// on the hero selection screen: begin straight at the story of the city
	public static void add(Scene scene) {
		final Image off = Arabic.text("ابدأ بقصة المدينة", 100, 8, 0xFFFFFFFF);
		final Image on = Arabic.text("ستبدأ بقصة المدينة ✓", 100, 8, 0xFFFFDD55);
		float x = (Camera.main.width - 112) / 2f;
		RedButton button = new RedButton("") {
			@Override
			protected void onClick() {
				TimeWatch.cityStart = !TimeWatch.cityStart;
				show(off, on);
			}
		};
		button.setRect(x, 26, 112, 20);
		scene.add(button);
		for (Image label : new Image[]{off, on}) {
			if (label == null) continue;
			label.x = x + 6;
			label.y = 30;
			scene.add(label);
		}
		show(off, on);
	}

	private static void show(Image off, Image on) {
		if (off != null) off.visible = !TimeWatch.cityStart;
		if (on != null) on.visible = TimeWatch.cityStart;
	}
}
'''

select = read('scenes/HeroSelectScene.java')
start = select.find('public void create()')
spot = select.find('fadeIn();', start)
if start < 0 or spot < 0:
    raise SystemExit('HeroSelectScene.create not found')
select = select[:spot] + ROOT + '.CityStartButton.add(HeroSelectScene.this);\n\t\t' + select[spot:]
(BASE / 'scenes/HeroSelectScene.java').write_text(select, encoding='utf-8')

FILES.update({
    'CityStartButton': imports('ui.RedButton com.watabou.noosa.Camera com.watabou.noosa.Image '
                               'com.watabou.noosa.Scene') + START_SRC,
})

W = ROOT + '.TimeWatch.'
PATCHES = {
    'actors/hero/Hero.java': [
        ('GameScene.ready();', '{}\n\t\t' + W + 'record();'),
        ('Ankh ankh = null;', 'if (' + W + 'saveFromDeath(this, cause)) return;\n\n\t\t{}'),
    ],
    'Dungeon.java': [
        ('bundle.put( BRANCH, branch );', '{}\n\t\t\tTimeWatch.store( bundle );'),
        ('branch = bundle.getInt( BRANCH );', '{}\n\t\tTimeWatch.load( bundle );'),
        ('LimitedDrops.reset();', '{}\n\t\tTimeWatch.reset();'),
        ('level.create();', '{}\n\t\tTimeWatch.furnish( level );'),
    ],
    'scenes/GameScene.java': [
        ('scene = null;', '{}\n\t\t' + W + 'applyPending();'),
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

keeper = read('actors/mobs/npcs/RatKing.java')
found = re.search(r'public\s+boolean\s+interact\s*\(\s*Char\s+(\w+)\s*\)\s*\{', keeper)
if not found:
    raise SystemExit('RatKing.interact not found')
keeper = (keeper[:found.end()] + '\n\t\t' + ROOT + '.TimeWatch.ratRemembers(' + found.group(1) + ');'
          + keeper[found.end():])
(BASE / 'actors/mobs/npcs/RatKing.java').write_text(keeper, encoding='utf-8')

print('mod applied with story; typing window:', typed, '; default action:', has_default)
