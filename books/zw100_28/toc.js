(function(){var D=[["l","p001.html","总序 听者有意"],["l","p002.html","儿子的大玩偶"],["l","p003.html","苹果的滋味"],["l","p004.html","小琪的那顶帽子"],["l","p005.html","我爱玛莉"],["l","p006.html","甘庚伯的黄昏"],["l","p007.html","玩火"],["l","p008.html","两万年的历史"],["l","p009.html","鲜红虾"],["l","p010.html","把瓶子升上去"],["l","p011.html","清道伕的孩子"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
