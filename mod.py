from pathlib import Path

BASE = Path('core/src/main/java/com/shatteredpixel/shatteredpixeldungeon')
PKG = 'com.shatteredpixel.shatteredpixeldungeon'

WATCH = '''package com.shatteredpixel.shatteredpixeldungeon;

import com.shatteredpixel.shatteredpixeldungeon.scenes.InterlevelScene;
import com.watabou.noosa.Game;
import com.watabou.utils.Bundle;
import com.watabou.utils.Callback;
import com.watabou.utils.FileUtils;

import java.util.ArrayList;

public class TimeWatch {

	private static final int MAX = 31;
	private static final ArrayList<Bundle[]> history = new ArrayList<>();
	private static String key = "";
	private static boolean skip = false;

	private static String currentKey() {
		return GamesInProgress.curSlot + ":" + Dungeon.seed + ":" + Dungeon.depth + ":" + Dungeon.branch;
	}

	public static synchronized void record() {
		if (!currentKey().equals(key)) {
			history.clear();
			key = currentKey();
			skip = false;
		}
		if (skip) {
			skip = false;
			return;
		}
		try {
			Dungeon.saveAll();
			int slot = GamesInProgress.curSlot;
			history.add(new Bundle[]{
					FileUtils.bundleFromFile(GamesInProgress.gameFile(slot)),
					FileUtils.bundleFromFile(GamesInProgress.depthFile(slot, Dungeon.depth, Dungeon.branch))
			});
			if (history.size() > MAX) history.remove(0);
		} catch (Exception e) {
			ShatteredPixelDungeon.reportException(e);
		}
	}

	public static synchronized void rewind(int steps) {
		if (!currentKey().equals(key) || history.size() < 2) return;
		steps = Math.min(steps, history.size() - 1);
		for (int i = 0; i < steps; i++) history.remove(history.size() - 1);
		Bundle[] old = history.get(history.size() - 1);
		try {
			int slot = GamesInProgress.curSlot;
			FileUtils.bundleToFile(GamesInProgress.gameFile(slot), old[0]);
			FileUtils.bundleToFile(GamesInProgress.depthFile(slot, Dungeon.depth, Dungeon.branch), old[1]);
		} catch (Exception e) {
			ShatteredPixelDungeon.reportException(e);
			return;
		}
		skip = true;
		Game.runOnRenderThread(new Callback() {
			@Override
			public void call() {
				InterlevelScene.mode = InterlevelScene.Mode.CONTINUE;
				Game.switchScene(InterlevelScene.class);
			}
		});
	}
}
'''

BUTTON = '''
		com.shatteredpixel.shatteredpixeldungeon.ui.RedButton watch =
				new com.shatteredpixel.shatteredpixeldungeon.ui.RedButton("TIME") {
			@Override
			protected void onClick() {
				if (Dungeon.hero == null || !Dungeon.hero.ready) return;
				GameScene.show(new com.shatteredpixel.shatteredpixeldungeon.windows.WndOptions(
						"Time Watch", "Go back how many moves?", "5", "10", "20", "30") {
					@Override
					protected void onSelect(int index) {
						int[] steps = {5, 10, 20, 30};
						com.shatteredpixel.shatteredpixeldungeon.TimeWatch.rewind(steps[index]);
					}
				});
			}
		};
		watch.camera = uiCamera;
		watch.setRect(2, uiCamera.height / 2f, 30, 18);
		add(watch);
'''

def patch(name, anchor, extra):
    path = BASE / name
    text = path.read_text(encoding='utf-8')
    if text.count(anchor) != 1:
        raise SystemExit('anchor not found once in ' + name)
    path.write_text(text.replace(anchor, anchor + extra), encoding='utf-8')

(BASE / 'TimeWatch.java').write_text(WATCH, encoding='utf-8')
patch('actors/hero/Hero.java', 'GameScene.ready();', '\n\t\t' + PKG + '.TimeWatch.record();')
patch('scenes/GameScene.java', 'add( toolbar );', BUTTON)
print('mod applied')
