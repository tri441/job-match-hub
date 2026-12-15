"""Rebuild illustrative synthetic fixtures; labels are role-judgement templates, not scorer output."""
import json
from pathlib import Path
root=Path(__file__).parent
roles=[
 ('Backend Python','Kỹ sư backend Python xây dựng REST API và cơ sở dữ liệu', ['Python','FastAPI','PostgreSQL'], 'Hồ Chí Minh',2,25),
 ('Frontend React','Frontend developer building accessible React web interfaces', ['React','TypeScript','CSS'],'Hà Nội',2,24),
 ('Data Analyst','Chuyên viên phân tích dữ liệu, báo cáo dashboard kinh doanh', ['SQL','Power BI','Excel'],'Hồ Chí Minh',1,22),
 ('DevOps Engineer','Cloud infrastructure, deployment automation and Linux operations', ['Docker','Linux','CI/CD'],'Đà Nẵng',3,32),
 ('QA Automation','Kiểm thử tự động và đảm bảo chất lượng phần mềm', ['Selenium','Python','Git'],'Hà Nội',1,20),
 ('Mobile Flutter','Build cross-platform mobile applications for customers', ['Flutter','Dart','REST API'],'Hồ Chí Minh',2,25),
 ('Java Backend','Lập trình viên Java phát triển dịch vụ Spring Boot', ['Java','Spring Boot','SQL'],'Hà Nội',2,27),
 ('ML NLP Engineer','Machine learning engineer for Vietnamese language processing', ['Python','PyTorch','NLP'],'Hồ Chí Minh',3,35),
 ('Product Designer','Thiết kế trải nghiệm người dùng và prototype sản phẩm', ['Figma','UML'],'Đà Nẵng',2,22),
 ('Junior Analyst','Entry level data reporting and spreadsheet analysis', ['Excel','SQL'],'Hồ Chí Minh',0,15),
 ('Python Intern','Thực tập Python hỗ trợ phát triển ứng dụng', ['Python','Git'],'Hà Nội',0,12),
 ('Web Developer','Full stack web apps and API integration', ['JavaScript','React','REST API'],'Hồ Chí Minh',1,22)]
# Explicit editorial relevance judgement per candidate occupation, independent of system scores.
grades=[ [3,0,1,1,1,0,2,1,0,0,2,1], [0,3,0,0,1,1,0,0,2,0,0,3],
 [1,0,3,0,0,0,1,1,0,3,0,0], [1,0,0,3,1,0,1,0,0,0,1,1],
 [1,1,0,1,3,0,0,0,0,0,2,1], [0,1,0,0,0,3,0,0,1,0,0,1],
 [2,0,1,1,0,0,3,0,0,0,1,1], [1,0,1,0,0,0,0,3,0,1,1,0],
 [0,2,0,0,0,1,0,0,3,0,0,1], [1,1,0,0,0,1,1,0,1,0,1,3]]
for split,n in [('dev',10),('test',20)]:
 jobs=[]; profiles=[]; labels=[]
 for i,(title,desc,skills,loc,yrs,sal) in enumerate(roles):
  jobs.append(dict(id=f'{split}-j{i:02}',title=title,description=desc,skills=skills,location=loc,min_years=yrs,salary_million_vnd=sal,language='vi' if i%2==0 else 'en'))
 for i in range(n):
  r=i%10; title,desc,skills,loc,yrs,sal=roles[r]
  p=dict(id=f'{split}-q{i:02}',language='vi' if i%2==0 else 'en',education=['Cử nhân công nghệ thông tin' if i%2==0 else 'Bachelor of Information Technology'],skills=skills[:],experience=[f'{title}: {desc}'],years=max(0,yrs-(i//10)),location=loc,salary_million_vnd=sal)
  if split=='test':
   p['experience'].append('Independent project: customer support platform' if i%2 else 'Dự án độc lập: nền tảng hỗ trợ khách hàng')
   p['salary_million_vnd'] = max(1, sal-1)
  profiles.append(p)
  for j,g in enumerate(grades[r]): labels.append(dict(query_id=p['id'],job_id=jobs[j]['id'],grade=g))
 (root/f'{split}.json').write_text(json.dumps(dict(profiles=profiles,jobs=jobs,labels=labels),ensure_ascii=False,indent=2)+'\n',encoding='utf8')
if __name__=='__main__': print('Synthetic fixtures regenerated')
