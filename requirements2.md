## Clarifying Assumptions
1. the 
2. should stall numerbs assgned 


#design
stall_manager.py                                    
reserve()
register_stall
Class 'Stall':
- constructor sets number, size and location
Class 'StallManager' -->constrcuto that will create an dictionary --> stalls keyed by stall number
    - add_stall(number, size, location): -->checks that number is not already in stalls, creates a Stall, stores it and returns it 
    - filter_stall(size=None, location=None) --> return all stalls matching the given size


fgf




A marketA market organizer wants a simple Python program to manage stalls for a one-day market. Vendors should be able to browse available stalls, reserve one, and cancel their reservation.
- Each stall has a unique stall number, a size, and a location (indoor or outdoor). New stalls start as available.
- The organizer can register stalls. Two stalls can have the same size and location, but their stall numbers must be different.
- Vendors can browse all available stalls or filter by size, location, or both.
- Reserving a stall makes it unavailable. Canceling the reservation makes it available again.
- The program should raise a clear error if someone tries to reserve an occupied stall or cancel a reservation that doesn’t exist.
Hover over a message to pin it