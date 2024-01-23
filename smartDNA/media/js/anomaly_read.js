$('#anomaly_read').on('click', function (e) {
	 
      $.ajax({
	  url: "/anomaly_read/",
	  type: "GET",
	  cache: "false",
	  dataType: "json",
	  success: function(data) {
	      console.log("This is working fine");
	      console.log(data.data);
	      // document.getElementById("myBtn").disabled = true;
	      // document.getElementById("myBtn").value = "Lock";
	      var x=document.getElementById("anomaly_read");
	      console.log(document.getElementById("anomaly_read").innerHTML);
	      if (data.data=="True"){
	      	x.innerHTML="Marked as Read";
	      	document.getElementById("anomaly_read").disabled = true;
	      	$('#anomaly_read').css('background-color', 'green');
	      	
	      	console.log("if loop");
	      }
	      else {
	  		x.innerHTML = "No New Messages";
	  		$('#anomaly_read').css('background-color', 'green');	  		
	  		console.log("else loop");
	       }   
	   },
	  error:function(xhr, ajaxOptions, thrownError) {
	      console.log("this is error");
         

	   }
	  });
       
});
 
