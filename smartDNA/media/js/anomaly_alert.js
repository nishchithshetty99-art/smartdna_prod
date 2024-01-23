$(window).load(function() {

	 $.ajax({
	  url: "/anomaly_blink/",
	  type: "GET",
	  cache: "false",
	  success: function(data) {
	  	console.log("working");
	  	var bool= data.data;
	  	console.log(bool);
	  	// console.log(bool["anamoly"]);
	  	if (data.data=="True"){
	  		$("#alert_container").css("display", "block") ; 
	  		alert("You have Unread Anomaly Registrations.");
	  		console.log("showww");
	  	}
	  	else {
	  		console.log("else part");
	  		$("#alert_container").css("display", "none") ; 
	  	}
     
	  },
	  error:function(xhr, ajaxOptions, thrownError) {
	      console.log("this is error");
	        console.log(xhr.status);
	        console.log(thrownError);
                
  		}

	});
});