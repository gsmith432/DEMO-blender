/* SPDX-FileCopyrightText: 2026 Blender Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

#include <ctime>
#include <limits>

#include "BLT_date_string.hh"

#include "testing/testing.h"

namespace blender::date_string::tests {

TEST(date_string, LocaltimeSafeMatchesLocaltimeForValidTimes)
{
  const time_t now = std::time(nullptr);
  const std::tm expected = *std::localtime(&now);
  const std::tm actual = localtime_safe(now);

  EXPECT_EQ(actual.tm_year, expected.tm_year);
  EXPECT_EQ(actual.tm_mon, expected.tm_mon);
  EXPECT_EQ(actual.tm_mday, expected.tm_mday);
  EXPECT_EQ(actual.tm_hour, expected.tm_hour);
  EXPECT_EQ(actual.tm_min, expected.tm_min);
  EXPECT_EQ(actual.tm_sec, expected.tm_sec);
}

TEST(date_string, LocaltimeSafeFallsBackToEpochWhenLocaltimeFails)
{
  /* On glibc, extreme time_t values make localtime() return nullptr (#161550). */
  const time_t invalid = std::numeric_limits<time_t>::max();
  ASSERT_EQ(std::localtime(&invalid), nullptr);

  const time_t zero = 0;
  const std::tm epoch = *std::localtime(&zero);
  const std::tm actual = localtime_safe(invalid);

  EXPECT_EQ(actual.tm_year, epoch.tm_year);
  EXPECT_EQ(actual.tm_mon, epoch.tm_mon);
  EXPECT_EQ(actual.tm_mday, epoch.tm_mday);
  EXPECT_EQ(actual.tm_hour, epoch.tm_hour);
  EXPECT_EQ(actual.tm_min, epoch.tm_min);
  EXPECT_EQ(actual.tm_sec, epoch.tm_sec);
}

TEST(date_string, DateFormats)
{
  std::tm value{};
  value.tm_year = 2026 - 1900;
  value.tm_mon = 7; /* August */
  value.tm_mday = 20;

  EXPECT_EQ(date(value, {}, DateFormat::LE_Slash), "20/08/2026");
  EXPECT_EQ(date(value, {}, DateFormat::LE_Dot), "20.08.2026");
  EXPECT_EQ(date(value, {}, DateFormat::LE_Dash), "20-08-2026");
  EXPECT_EQ(date(value, {}, DateFormat::ME_Slash), "08/20/2026");
  EXPECT_EQ(date(value, {}, DateFormat::BE_Slash), "2026/08/20");
  EXPECT_EQ(date(value, {}, DateFormat::BE_Dot), "2026.08.20");
  EXPECT_EQ(date(value, {}, DateFormat::BE_Dash), "2026-08-20");
}

TEST(date_string, TimeFormats)
{
  std::tm morning{};
  morning.tm_hour = 9;
  morning.tm_min = 5;
  EXPECT_EQ(time(morning, TimeFormat::H24), "09:05");
  EXPECT_EQ(time(morning, TimeFormat::H12), "9:05 AM");

  std::tm noon{};
  noon.tm_hour = 12;
  noon.tm_min = 0;
  EXPECT_EQ(time(noon, TimeFormat::H12), "12:00 PM");

  std::tm midnight{};
  midnight.tm_hour = 0;
  midnight.tm_min = 30;
  EXPECT_EQ(time(midnight, TimeFormat::H12), "12:30 AM");

  std::tm evening{};
  evening.tm_hour = 23;
  evening.tm_min = 59;
  EXPECT_EQ(time(evening, TimeFormat::H24), "23:59");
  EXPECT_EQ(time(evening, TimeFormat::H12), "11:59 PM");
}

TEST(date_string, DatetimeTodayYesterdayAndAbsolute)
{
  std::tm now{};
  now.tm_year = 2026 - 1900;
  now.tm_mon = 7;
  now.tm_mday = 20;
  now.tm_yday = 231;
  now.tm_hour = 15;
  now.tm_min = 0;
  now.tm_isdst = -1;

  std::tm today = now;
  today.tm_hour = 8;
  today.tm_min = 15;

  std::tm yesterday = now;
  yesterday.tm_mday = 19;
  yesterday.tm_yday = 230;
  yesterday.tm_hour = 22;
  yesterday.tm_min = 10;

  std::tm older = now;
  older.tm_mday = 1;
  older.tm_yday = 212;
  older.tm_hour = 10;
  older.tm_min = 45;

  EXPECT_EQ(datetime(today, {}, DateFormat::BE_Dash, TimeFormat::H24, &now, "Today", "Yesterday"),
            "Today 08:15");
  EXPECT_EQ(
      datetime(yesterday, {}, DateFormat::BE_Dash, TimeFormat::H24, &now, "Today", "Yesterday"),
      "Yesterday 22:10");
  EXPECT_EQ(datetime(older, {}, DateFormat::BE_Dash, TimeFormat::H24, &now, "Today", "Yesterday"),
            "2026-08-01 10:45");
}

}  // namespace blender::date_string::tests
