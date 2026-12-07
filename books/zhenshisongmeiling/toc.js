(function(){var D=[["l","p01.html","序论 宋美龄性格评析"],["g","上篇 我在宋美龄身边的日子"],["l","p02.html","第一章 纵论宋美龄"],["l","p03.html","第二章 我所服务的宋美龄"],["l","p04.html","第三章 宋美龄生活片断"],["g","中篇 大陆秘史之部"],["l","p05.html","第一章 买办家庭，天之骄女"],["l","p06.html","第二章 初恋情人是刘纪文？"],["l","p07.html","第三章 蒋宋婚姻，轰动上海"],["l","p08.html","第四章 丈夫授权，参与政事"],["g","下篇Ⅰ “我将再起”？"],["l","p09.html","第一章 凄怆归来，夫妻残照"],["l","p10.html","第二章 桥牌“集资”，“中华振兴”"],["l","p11.html","第三章 赴美求援，夫妻和战"],["l","p12.html","第四章 “外交”战场，落花流水"],["l","p13.html","第五章 八方“朝贡”，金碧辉煌"],["l","p14.html","第六章 官邸脸谱，大内乾坤"],["g","下篇Ⅱ 草山落日"],["l","p15.html","第一章 丈夫其萎，妻子神伤"],["l","p16.html","第二章 两岸相隔，双龄对话"],["l","p17.html","第三章 老干新枝，如何再起"],["l","p18.html","第四章 士林垂暮，挥别蓬岛"],["l","p19.html","跋"],["l","p20.html","宋美龄生平年表"],["l","p21.html","后记"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
