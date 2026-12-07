(function(){var D=[["l","p01.html","序言"],["l","p02.html","第一章 煊赫祖宗业 巍然征服功"],["l","p03.html","第二章 总领漠南事 远征大理国"],["l","p04.html","第三章 角逐大汗位 定鼎开平城"],["l","p05.html","第四章 创建元王朝 附会汉地法"],["l","p06.html","第五章 平定李璮乱 罢黜汉世侯"],["l","p07.html","第六章 倚重阿合马 专权二十年"],["l","p08.html","第七章 渡江灭赵宋 南北共一家"],["l","p09.html","第八章 行省抚江南 帝师辖吐蕃"],["l","p10.html","第九章 分治四等人 怀柔南降臣"],["l","p11.html","第十章 冬夏巡幸两都 内外布列军卫"],["l","p12.html","第十一章 亲贵享封邑 皇子总重兵"],["l","p13.html","第十二章 萧墙叛王祸 朔漠御驾征"],["l","p14.html","第十三章 扬威伐海外 黩武丧舟师"],["l","p15.html","第十四章 站赤通天下 货舶渡大洋"],["l","p16.html","第十五章 倚守敬巧工 用札氏西技"],["l","p17.html","第十六章 学儒重致用 崇教告天神"],["l","p18.html","第十七章 暮年多事秋 朝堂风雨骤"],["l","p19.html","第十八章 后宫子孙众 皇位传承难"],["l","p20.html","第十九章 蒙汉杂糅梦 功过纷纭说"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
