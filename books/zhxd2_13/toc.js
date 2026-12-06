(function(){var D=[["l","p01.html","写在重印本的前面"],["l","p02.html","例言"],["l","p03.html","绪言"],["g","第一编 历代灾荒的史实分析"],["l","p04.html","第一章 灾荒的实况"],["l","p05.html","第二章 灾荒的成因"],["l","p06.html","第三章 灾荒的实际影响"],["g","第二编 历代救荒思想的发展"],["l","p07.html","第一章 天命主义的禳弭论"],["l","p08.html","第二章 消极救济论"],["l","p09.html","第三章 积极预防论"],["g","第三编 历代救荒政策的实施"],["l","p10.html","第一章 关于巫术的记载"],["l","p11.html","第二章 历代消极救荒的政策"],["l","p12.html","第三章 历代积极救荒的政策"],["g","附录"],["l","p13.html","附录 中国历代救荒大事年表"],["l","p14.html","邓拓先生学术年表"],["l","p15.html","邓拓先生与《中国救荒史》"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
