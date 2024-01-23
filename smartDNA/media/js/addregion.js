$('#addregion').on('click', function (e) {
        
    
	  var state = document.getElementById("stateid").value;
          console.log(state);

	  if (state == "") {
        console.log("Empty State");

	  }
	  
      else {

	  $.ajax({
	  url: "/add_region/",
	  type: "POST",
	  data: {"state": state},
	  cache: "false",
	  dataType: "json",
	  success: function(data) {
               $( "#map" ).load(window.location.href + " #map" );

	   },
	  error:function(xhr, ajaxOptions, thrownError) {
	      console.log("this is error");
              location.reload();

	   }
	  });

	}
        
});
 
