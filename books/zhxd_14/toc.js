(function(){var D=[["l","p01.html","第一章 总论"],["l","p02.html","第二章 秦代事迹"],["l","p03.html","第三章 秦汉兴亡"],["l","p04.html","第四章 汉初事迹"],["l","p05.html","第五章 汉中叶事迹"],["l","p06.html","第六章 汉末事迹"],["l","p07.html","第七章 新室始末"],["l","p08.html","第八章 后汉之兴"],["l","p09.html","第九章 后汉盛世"],["l","p10.html","第十章 后汉衰乱"],["l","p11.html","第十一章 后汉乱亡"],["l","p12.html","第十二章 三国始末"],["l","p13.html","第十三章 秦汉时社会组织"],["l","p14.html","第十四章 秦汉时社会等级"],["l","p15.html","第十五章 秦汉时人民生计情形"],["l","p16.html","第十六章 秦汉时实业"],["l","p17.html","第十七章 秦汉时人民生活"],["l","p18.html","第十八章 秦汉政治制度"],["l","p19.html","第十九章 秦汉学术"],["l","p20.html","第二十章 秦汉宗教"],["l","p21.html","吕思勉先生学术年表"],["l","p22.html","吕思勉及其《秦汉史》"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
