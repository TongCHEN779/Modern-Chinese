(function(){var D=[["l","p001.html","几句话"],["l","p002.html","序言"],["l","p003.html","第一部 一个流蓝色血的男人"],["l","p004.html","第二部 遥远的往事"],["l","p005.html","第三部 严重伤害"],["l","p006.html","第四部 太空计划中的神秘人物"],["l","p007.html","第五部 莫名其妙打一架"],["l","p008.html","第六部 偷运"],["l","p009.html","第七部 神秘硬金属箱"],["l","p010.html","第八部 博士女儿的恋人"],["l","p011.html","第九部 逼问神秘人物"],["l","p012.html","第十部 古老的传说"],["l","p013.html","第十一部 月神会"],["l","p014.html","第十二部 井上家族的传家神器"],["l","p015.html","第十三部 科学权威的见解"],["l","p016.html","第十四部 某国大使亲自出马"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
