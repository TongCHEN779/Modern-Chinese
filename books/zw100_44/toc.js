(function(){var D=[["g","南北极"],["l","p001.html","改订本题记"],["l","p002.html","黑旋风"],["l","p003.html","咱们的世界"],["l","p004.html","手指"],["l","p005.html","南北极"],["l","p006.html","生活在海上的人们"],["l","p007.html","偷面包的面包师"],["l","p008.html","断了条胳膊的人"],["l","p009.html","油布"],["g","公墓"],["l","p010.html","自序"],["l","p011.html","被当作消遣品的男子"],["l","p012.html","莲花落"],["l","p013.html","夜总会里的五个人"],["l","p014.html","CRAVEN“A”"],["l","p015.html","公墓"],["l","p016.html","夜"],["l","p017.html","上海的狐步舞（一个断片）"],["l","p018.html","黑牡丹"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
