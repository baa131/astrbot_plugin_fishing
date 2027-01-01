"""钓鱼插件数据库层测试。

fishing/db.py 只依赖 sqlite3，可脱离 AstrBot 运行时独立测试。
重点回归 issue #3：首次签到的新用户签到奖励丢失。
"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fishing.db import FishingDB


class UpdateUserCoinsTest(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.db = FishingDB(os.path.join(self.tmpdir, "fishing.db"))
        self.db.initialize_fish_types()

    def tearDown(self):
        import shutil

        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_new_user_check_in_keeps_reward(self):
        """issue #3 回归：从未建过档的用户第一次 /钓鱼签到，奖励必须落到账上。

        修复前 update_user_coins 直接 UPDATE，用户行不存在时影响 0 行，
        奖励静默丢失；随后 get_user_coins 建户返回初始 100 金币，
        用户看到"获得 150 金币"但实际余额仍是 100。
        """
        user = "10000"
        self.assertFalse(self.db.has_checked_in_today(user))

        # 模拟 daily_check_in 的写路径（fishing/fishing.py:174-176）
        reward = 150
        self.db.update_user_coins(user, reward)
        self.db.record_check_in(user)

        total = self.db.get_user_coins(user)
        # 建户初始 100 + 签到奖励 150
        self.assertEqual(total, 250)
        self.assertTrue(self.db.has_checked_in_today(user))

    def test_update_coins_creates_user_when_missing(self):
        """对不存在用户调用 update_user_coins 应建户后再变更，而非静默 no-op。"""
        self.db.update_user_coins("20000", 30)
        # 初始 100 + 30
        self.assertEqual(self.db.get_user_coins("20000"), 130)

    def test_existing_user_coins_unchanged_semantics(self):
        """已建档用户签到，只在原余额上加奖励，不重复发初始金币。"""
        user = "30000"
        self.db.get_user_coins(user)  # 建户 100
        self.db.update_user_coins(user, 50)
        self.assertEqual(self.db.get_user_coins(user), 150)

    def test_deduction_clamped_path_still_works(self):
        """扣费路径（钓鱼消耗金币）在已建档用户上行为不变。"""
        user = "40000"
        self.db.get_user_coins(user)  # 建户 100
        self.db.update_user_coins(user, -50)
        self.assertEqual(self.db.get_user_coins(user), 50)

    def test_sell_fish_flow_no_silent_loss(self):
        """卖鱼加币路径对不存在档案的用户也不应丢币。"""
        self.db.update_user_coins("50000", 80)
        self.assertEqual(self.db.get_user_coins("50000"), 180)


if __name__ == "__main__":
    unittest.main()
