(function(){var D=[["l","p01.html","前言"],["g","阅读提示"],["l","p02.html","第1节 《自由女性》叙事概要与阅读要点"],["l","p03.html","第2节 《黑色笔记》叙事概要与阅读要点"],["l","p04.html","第3节 《红色笔记》叙事概要与阅读要点"],["l","p05.html","第4节 《黄色笔记》叙事概要与阅读要点"],["l","p06.html","第5节 《蓝色笔记》叙事概要与阅读要点"],["l","p07.html","第6节 内置《金色笔记》叙事概要与阅读要点"],["g","背景材料"],["l","p08.html","形式也是内容——《金色笔记》译者序"],["l","p09.html","《金色笔记》中的文论"],["l","p10.html","莱辛的一封信：解码《金色笔记》的一把钥匙"],["l","p11.html","我与莱辛的交往"],["l","p12.html","关于诺贝尔文学奖颁奖词的翻译"],["l","p13.html","与学生谈《金色笔记》"],["l","p14.html","多丽丝·莱辛在中国"],["l","p15.html","国内《金色笔记》研究综述"],["g","附录"],["l","p16.html","附录Ⅰ 莱辛《金色笔记》前言"],["l","p17.html","附录Ⅱ 《金色笔记》人物表"],["l","p18.html","附录Ⅲ 莱辛著作一览表"],["l","p19.html","附录Ⅳ 莱辛生平与获奖年表"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
