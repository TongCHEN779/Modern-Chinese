(function(){var D=[["l","p01.html","序"],["l","p02.html","《中国法制史》1934年版序"],["g","第一编 总论"],["l","p03.html","第一章 开宗明义"],["l","p04.html","第二章 探源索流"],["l","p05.html","第三章 固有法系"],["l","p06.html","第四章 重要典籍"],["g","第二编 各论"],["l","p07.html","第一章 组织法规"],["l","p08.html","第二章 人事法规"],["l","p09.html","第三章 刑事法规"],["l","p10.html","第四章 家族制度"],["l","p11.html","第五章 婚姻制度"],["l","p12.html","第六章 食货制度"],["g","第三编 后论"],["l","p13.html","第一章 礼刑合一"],["l","p14.html","第二章 今古相通"],["l","p15.html","陈顾远先生学术年表"],["l","p16.html","不可不读的《中国法制史概要》"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
