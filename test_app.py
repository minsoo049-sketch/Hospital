import unittest,json,copy
from datetime import date
from unittest.mock import patch
from bs4 import BeautifulSoup
import server,build,fatima
class Test(unittest.TestCase):
 def test_7_hospitals_25_doctors(self):
  self.assertEqual(len(server.SEED),7)
  self.assertEqual(sum(len(h['rows']) for h in server.SEED),25)
 def test_three_views_one_doctor_row(self):
  soup=BeautifulSoup(build.render(server.SEED,'2026-12-14'),'html.parser')
  self.assertEqual(len(soup.select('article[id^="h-"]')),7)
  self.assertEqual(len(soup.select('article[id^="d-"]')),7)
  self.assertEqual(len(soup.select('#h-ajou tbody tr')),5)
  self.assertIn('오후 휴진',soup.select_one('#h-ajou').get_text())
 def test_old_week_not_reused(self):
  soup=BeautifulSoup(build.render(server.SEED,'2026-12-21'),'html.parser')
  self.assertNotIn('오후 휴진',soup.select_one('#h-ajou').get_text())
  self.assertIn('오전 ?',soup.select_one('#h-ajou').get_text())
 def test_unknown_symbol(self):
  self.assertEqual(fatima.status(BeautifulSoup('<td><img src="unknown.png"></td>','html.parser').td),'?')
 def test_fatima_dates(self):
  header=''.join(f'<th>2026-12-{i}</th>' for i in range(14,20))
  rows='<tr><th>오전</th><td>진료</td><td>휴진</td><td>진료없음</td><td>진료</td><td>진료</td><td>진료</td></tr>'
  soup=BeautifulSoup('<table><tr><th>시간</th>'+header+'</tr>'+rows+'</table>','html.parser')
  r=fatima.parse_month(soup,date(2026,12,14));self.assertEqual(r['am'][:3],['D','X','-'])
  self.assertEqual(fatima.parse_month(soup,date(2026,12,21))['am'],['?']*6)
 def test_failure_keeps_date_and_flags(self):
  h=server.SEED[0]
  with patch('server.get',side_effect=OSError('offline')):r=server.collect(h)
  self.assertEqual(r['week'],h['week']);self.assertEqual(r['state'],'error')
 def test_no_date_assumption(self):
  s=BeautifulSoup('<table><tr><th>월 14</th><th>화 15</th><th>수 16</th><th>목 17</th><th>금 18</th><th>토 19</th></tr></table>','html.parser')
  self.assertIsNone(server.week_from(s,s.table))
 def test_live_page(self):
  s=build.render(server.SEED,'2026-12-14',live=True,autoload=True)
  self.assertIn('/manifest.webmanifest',s);self.assertIn('/?refresh=1',s)
if __name__=='__main__':unittest.main()
