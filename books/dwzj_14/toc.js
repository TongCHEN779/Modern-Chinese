(function(){var D=[["l","p01.html","自序"],["l","p02.html","第一章 武氏家世"],["l","p03.html","第二章 武氏的人格与初入宫"],["l","p04.html","第三章 二度入宫及初期发展"],["l","p05.html","第四章 皇后之路"],["l","p06.html","第五章 从皇后到二圣：武后个人权威的发展"],["l","p07.html","第六章 武后的家庭角色和母仪"],["l","p08.html","第七章 天皇晚年局面与太后临朝"],["l","p09.html","第八章 政权斗争：临朝与肃反"],["l","p10.html","第九章 大周革命"],["l","p11.html","第十章 女皇的治术：神道设教"],["l","p12.html","第十一章 女皇的统治风格"],["l","p13.html","第十二章 大周的政治、经济与财政"],["l","p14.html","第十三章 大周的国防外交"],["l","p15.html","第十四章 大周的社会与文化"],["l","p16.html","第十五章 情夫、亲子与侄子：女皇晚年的感情与危机"],["l","p17.html","第十六章 神龙政变与大周覆亡"],["l","p18.html","附：征引书目"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
