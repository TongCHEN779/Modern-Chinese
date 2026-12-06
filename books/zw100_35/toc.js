(function(){var D=[["l","p001.html","异域（代序）"],["l","p002.html","序"],["l","p003.html","第一章 元江绝地大军溃败"],["l","p004.html","第二章 四小时掩护下退向缅甸"],["l","p005.html","第三章 中缅第一次大战"],["l","p006.html","第四章 反攻云南"],["l","p007.html","附录一 邓克保致编者函一"],["l","p008.html","第五章 中缅第二次大战"],["l","p009.html","第六章 胜利带给我们撤退"],["l","p010.html","附录二 邓克保致编者函二"],["l","p011.html","邓克保《异域》重印校稿后记"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
